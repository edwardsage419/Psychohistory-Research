"""Goal plan, scoped near-term native trial, and explicitly reported ongoing outcomes."""
from copy import deepcopy
from datetime import datetime,timedelta,timezone
from product24 import WorkspaceHistory,DATED_ACTION,ERR,safe,hashval,need,norm,clock
from decision_history import label,integer
from workspace24 import draft,FORM_SCOPE,exact
from goal25 import validate,compare,solve,day,ACTION,DIMS
from card25 import compare_card,progress_card

SAVE_GOAL='确认仅保存选定的本人目标及条件性计划，不预留资源'
DELETE_GOAL='确认逻辑删除该本人目标、全部计划版本与成果报告'
EXPORT_GOAL='仅导出本人的目标计划版本及有效成果报告至本地调用方'
OBS_ACTION={'add':'仅保存本人报告的目标成果与任务状态','correct':'更正该条本人目标成果报告','withdraw':'撤回该条本人目标成果报告'}
def localdate(ts,offset):return ts.astimezone(timezone(timedelta(minutes=offset))).date()
def contract(s):
    by={p['id']:p for p in s['periods']}
    return norm({g['id']:dict(metric=g['metric'],unit=g['unit'],target=g['target'],deadline_exclusive=by[g['deadline']]['end']) for g in s['goals']})

class GoalHistory(WorkspaceHistory):
    def goal_draft(self,owner,token,turns):
        try:
            with self.lock,self.j.tx() as db:
                self.j.read(db,owner,token);a=draft(turns)
                return safe('GOAL_DRAFT_ONLY',source_hash=a['source_hash'],quantity_candidates=a['quantity_candidates'],
                    question='你想在什么日期前达到什么可以记录的结果？',record_write=False)
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)

    def plan_compare(self,owner,token,turns,s,action):
        try:
            with self.lock,self.hub._lock,self.j.tx() as db:
                self.j.read(db,owner,token);a=draft(turns)
                validate(s);need(day(s['as_of'])==localdate(self.hub._clock(),s['timezone_offset_minutes']),'scenario_date_needs_refresh')
                out=compare(s,action);out['source_hash']=a['source_hash']
                out['card']=compare_card(s,out['rows'])
                return out
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)

    def goal_record(self,s,record):
        r=s.get('goals25',{}).get(record);need(r and r['versions'],'goal_record_missing')
        prev='GENESIS'
        for i,row in enumerate(r['versions'],1):
            b=row['body'];need(row['digest']==hashval(b) and b['previous']==prev and b['revision']==i,'goal_plan_chain_integrity')
            prev=row['digest']
        prev='GENESIS'
        for i,row in enumerate(r['reports'],1):
            b=row['body'];need(row['digest']==hashval(b) and b['previous']==prev and b['sequence']==i,'goal_report_chain_integrity')
            prev=row['digest']
        return r
    def plan_body(self,state,g,owner,record,prior,turns,scenario,chosen):
        label(record);integer(prior);need(hashval(record) not in state.get('goal25_deleted',[]),'deleted_goal_identity_not_reused');src=draft(turns);validate(scenario)
        now=self.hub._clock();need(day(scenario['as_of'])==localdate(now,scenario['timezone_offset_minutes']),'scenario_date_needs_refresh')
        result=solve(scenario,chosen);need(result['status']=='FEASIBLE_UNDER_DECLARED_PERIOD_CAPS','only_explicit_feasible_conditional_plan_can_save')
        old=state.get('goals25',{}).get(record);last='GENESIS'
        if old:
            old=self.goal_record(state,record);need(len(old['versions'])==prior,'stale_plan_revision')
            prior_body=old['versions'][-1]['body'];need(contract(prior_body['scenario'])==contract(scenario),'goal_contract_change_requires_distinct_goal_record')
            # Keep period assumptions explicit; no silently changing a reported target or time zone.
            need(prior_body['scenario']['timezone_offset_minutes']==scenario['timezone_offset_minutes'],'timezone_change_requires_distinct_record')
            last=old['versions'][-1]['digest']
        else:need(prior==0,'record_missing')
        return norm(dict(owner=owner,generation=g,record=record,prior=prior,action=SAVE_GOAL,
            scenario=scenario,source_hash=src['source_hash'],chosen=sorted(chosen),projection=result,previous=last))
    def plan_review(self,owner,token,record,prior,turns,scenario,chosen):
        try:
            with self.lock,self.hub._lock,self.j.tx() as db:
                s,g,h=self.j.read(db,owner,token);b=self.plan_body(s,g,owner,record,prior,turns,scenario,chosen)
                return self.issue('goal25plan',dict(b,ephemeral_turns=deepcopy(turns)),dict(record=record,action=SAVE_GOAL,revision=prior+1,
                    goals=scenario['goals'],assumptions=scenario['periods'],chosen=b['chosen'],projection=b['projection'],warning='仅本地条件性计划快照；无预留、付款、实际结果或训练权限。'))
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def plan_accept(self,owner,token,nonce,digest,action):
        try:
            with self.lock,self.hub._lock,self.j.tx(True) as db:
                b=self.take('goal25plan',nonce,digest,owner,action);s,g,h=self.j.read(db,owner,token)
                fresh=self.plan_body(s,g,owner,b['record'],b['prior'],b['ephemeral_turns'],b['scenario'],b['chosen'])
                need(fresh=={k:v for k,v in b.items() if k!='ephemeral_turns'},'goal_plan_source_or_generation_changed')
                payload=dict(revision=b['prior']+1,previous=b['previous'],source_hash=b['source_hash'],scenario=b['scenario'],
                    chosen=b['chosen'],projection=b['projection'],saved_at=self.hub._clock().isoformat(),scope='CONDITIONAL_PLAN_FROZEN_BEFORE_FUTURE_REPORTS')
                row=dict(body=payload,digest=hashval(payload))
                r=s.setdefault('goals25',{}).setdefault(b['record'],dict(versions=[],reports=[]));r['versions'].append(row)
                n=self.j.write(db,owner,s,g,h,dict(kind='goal25_plan',record_hash=hashval(b['record']),plan_digest=row['digest']))
            self.items.pop(nonce,None)
            return safe('GOAL_PLAN_SAVED_ONLY',generation=n,record_write=True,revision=payload['revision'],plan_digest=row['digest'])
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)

    def active_reports(self,r):
        active={};seen=set()
        for row in r['reports']:
            e=row['body'];key=e['id'];old=active.get(key)
            if e['kind']=='add':
                need(key not in seen and e['prior_report']=='GENESIS','duplicate_report_identity');seen.add(key);active[key]=row
            else:
                need(old and e['prior_report']==old['digest'],'invalid_report_revision_chain')
                if e['kind']=='withdraw':active.pop(key)
                else:need(e['kind']=='correct','invalid_report_kind');active[key]=row
        return active,seen
    def obs_body(self,s,g,owner,record,revision,kind,obs_id,prior,report):
        need(kind in OBS_ACTION,'unsupported_outcome_action');label(obs_id);r=self.goal_record(s,record)
        active,seen=self.active_reports(r);old=active.get(obs_id)
        need((kind=='add' and obs_id not in seen and prior=='GENESIS') or (kind!='add' and old and prior==old['digest']),'stale_or_mismatched_report')
        integer(revision,1,len(r['versions']));v=r['versions'][revision-1];b=v['body'];scenario=b['scenario'];goals={x['id']:x for x in scenario['goals']}
        if kind=='withdraw':
            need(report is None and old['body']['revision']==revision,'withdraw_exact_revision_required');payload=None
        else:
            exact(report,'goal metric unit observed_at value completed_tasks effort_record_ids')
            goal=report['goal'];need(goal in goals and report['metric']==goals[goal]['metric'] and report['unit']==goals[goal]['unit'],'goal_metric_unit_mismatch')
            at=clock(report['observed_at']);now=self.hub._clock();need(clock(b['saved_at'])<=at<=now,'observation_outside_observed_time')
            if revision<len(r['versions']):need(at<clock(r['versions'][revision]['body']['saved_at']),'observation_outside_plan_revision_time')
            if report['value'] is not None:integer(report['value'],0,10**9)
            ps=[p for p in scenario['paths'] if p['id'] in b['chosen'] and p['goal']==goal];need(len(ps)==1,'selected_path_identity')
            tasks=report['completed_tasks']
            if tasks is not None:need(isinstance(tasks,list) and len(set(tasks))==len(tasks) and set(tasks)<=set(ps[0]['tasks']),'explicit_selected_task_report')
            ids=report['effort_record_ids'];need(isinstance(ids,list) and len(ids)<=4 and len(set(ids))==len(ids),'bounded_effort_links')
            links=[]
            for k in ids:
                rr=self.retro_current(s,k);need(not rr['withdrawn'],'withdrawn_effort_not_linkable')
                need(day(rr['value']['end_exclusive'])<=localdate(at,scenario['timezone_offset_minutes']),'effort_period_not_observed_yet')
                links.append(dict(record_hash=hashval(k),digest=rr['digest']))
            need(report['value'] is not None or tasks is not None or links,'no_reported_observation')
            if kind=='correct':
                o=old['body'];need(o['revision']==revision and o['report']['goal']==goal and o['report']['observed_at']==report['observed_at'],'correction_cannot_change_measurement_identity')
            need(not any(k!=obs_id and x['body']['report']['goal']==goal and clock(x['body']['report']['observed_at'])==at for k,x in active.items()),'same_goal_timestamp_requires_correction')
            payload=norm(dict(goal=goal,metric=report['metric'],unit=report['unit'],observed_at=report['observed_at'],
                value=report['value'],completed_tasks=tasks,effort_links=links,scope='SELF_REPORTED_CUMULATIVE_GOAL_LEVEL_OR_TASK_STATUS',causal_effect=None))
        return norm(dict(owner=owner,generation=g,record=record,revision=revision,plan_digest=v['digest'],kind=kind,id=obs_id,prior=prior,
            raw_report=report,payload=payload,action=OBS_ACTION[kind]))
    def outcome_review(self,owner,token,record,revision,kind,obs_id,prior,report):
        try:
            with self.lock,self.hub._lock,self.j.tx() as db:
                s,g,h=self.j.read(db,owner,token);b=self.obs_body(s,g,owner,record,revision,kind,obs_id,prior,report)
                return self.issue('goal25outcome',b,dict(action=b['action'],record=record,revision=revision,kind=kind,report=b['payload'],warning='仅本人报告，投入时间与任务完成不能自动推断成果。'))
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def outcome_accept(self,owner,token,nonce,digest,action):
        try:
            with self.lock,self.hub._lock,self.j.tx(True) as db:
                b=self.take('goal25outcome',nonce,digest,owner,action);s,g,h=self.j.read(db,owner,token)
                fresh=self.obs_body(s,g,owner,b['record'],b['revision'],b['kind'],b['id'],b['prior'],b['raw_report']);need(fresh==b,'outcome_source_revision_or_generation_changed')
                r=self.goal_record(s,b['record']);rr=r['reports'];prev=rr[-1]['digest'] if rr else 'GENESIS'
                body=dict(sequence=len(rr)+1,previous=prev,revision=b['revision'],plan_digest=b['plan_digest'],kind=b['kind'],id=b['id'],
                    prior_report=b['prior'],report=b['payload'],accepted_at=self.hub._clock().isoformat())
                row=dict(body=body,digest=hashval(body));rr.append(row)
                n=self.j.write(db,owner,s,g,h,dict(kind='goal25_outcome_'+b['kind'],record_hash=hashval(b['record']),report_digest=row['digest']))
            self.items.pop(nonce,None)
            return safe('GOAL_OUTCOME_REPORTED_ONLY',generation=n,record_write=True,report_digest=row['digest'])
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)

    def progress_body(self,s,record):
        r=self.goal_record(s,record);v=r['versions'][-1];b=v['body'];cts=contract(b['scenario']);active,_=self.active_reports(r)
        retro={hashval(k):self.retro_current(s,k) for k in s.get('retro23',{})}
        out=[]
        for id,targ in cts.items():
            rows=sorted([x for x in active.values() if x['body']['report']['goal']==id],key=lambda x:clock(x['body']['report']['observed_at']))
            meas=[x['body']['report'] for x in rows if x['body']['report']['value'] is not None]
            actual=meas[-1] if meas else None
            task_reports=[x['body'] for x in rows if x['body']['report']['completed_tasks'] is not None and x['body']['revision']==b['revision']]
            last_task=task_reports[-1]['report'] if task_reports else None
            deadline=day(targ['deadline_exclusive']);offset=b['scenario']['timezone_offset_minutes']
            evidence=[x for x in meas if x['value']>=targ['target'] and localdate(clock(x['observed_at']),offset)<deadline]
            links=[]
            for x in rows:
                for ll in x['body']['report']['effort_links']:
                    t=retro.get(ll['record_hash'])
                    status='CURRENT_REPORTED_LINK' if t and not t['withdrawn'] and t['digest']==ll['digest'] else 'WITHDRAWN_CHANGED_OR_UNAVAILABLE'
                    links.append(dict(record_hash=ll['record_hash'],status=status))
            out.append(dict(goal=id,target=targ['target'],metric=targ['metric'],unit=targ['unit'],deadline_exclusive=targ['deadline_exclusive'],
                last_observed_value=None if actual is None else actual['value'],last_observed_at=None if actual is None else actual['observed_at'],
                reported_remaining=None if actual is None else max(0,targ['target']-actual['value']),
                threshold_reported_before_deadline=True if evidence else None,causal_improvement=None,
                current_revision_completed_tasks=None if last_task is None else last_task['completed_tasks'],effort_links=links))
        return dict(record=record,revision=b['revision'],plan_digest=v['digest'],report_head=r['reports'][-1]['digest'] if r['reports'] else 'GENESIS',current_projection=b['projection'],goals=out,
                    active_outcome_reports=len(active),actual_not_summed=True,card=progress_card(out))
    def goal_progress(self,owner,token,record):
        try:
            with self.lock,self.j.tx() as db:
                s,g,h=self.j.read(db,owner,token);return safe('GOAL_PROGRESS_ONLY',generation=g,progress=self.progress_body(s,record),record_write=False)
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)

    def first_body(self,s,g,record,turns):
        r=self.goal_record(s,record);v=r['versions'][-1];b=v['body'];sc=b['scenario'];period=sc['periods'][0]
        need(day(sc['as_of'])==localdate(self.hub._clock(),sc['timezone_offset_minutes']),'refresh_goal_scenario_before_current_trial')
        ids=set(b['projection']['current_tasks']);need(1<=len(ids)<=6,'current_stage_requires_bounded_nonempty_tasks')
        active,_=self.active_reports(r);reported={k for x in active.values() for k in (x['body']['report']['completed_tasks'] or [])}
        need(not (ids&reported),'reported_completed_task_requires_revised_plan')
        ts=[t for t in sc['tasks'] if t['id'] in ids]
        dependencies=[[p,t['id']] for t in ts for p in t['predecessors']];need(all(p in ids for p,z in dependencies),'current_stage_missing_predecessor')
        f=dict(scope=FORM_SCOPE,source_hash=draft(turns)['source_hash'],period='明确的当前试算窗口',currency=sc['currency'],dimensions=list(DIMS),
             capacity=period['capacity'],mandatory=period['mandatory'],items=[dict(id=t['id'],label=t['label'],cash_minor=t['cash_minor'],minutes=t['minutes']) for t in ts],
             pending_cash_minor=None)
        return norm(dict(status='CURRENT_STAGE_DRAFT_ONLY',generation=g,plan_digest=v['digest'],packet_hash=hashval(f),form=f,dependencies=dependencies,
                         period=period,offset=sc['timezone_offset_minutes'],future_tasks_excluded=[t['task'] for t in b['projection']['witness'] if t['kind']=='FUTURE_ASSUMPTION'],record_write=False))
    def first_stage(self,owner,token,record,turns):
        try:
            with self.lock,self.hub._lock,self.j.tx() as db:
                s,g,h=self.j.read(db,owner,token);return self.first_body(s,g,record,turns)
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def current_stage_trial(self,owner,token,record,turns,plan_digest,request,action):
        try:
            with self.lock,self.hub._lock,self.j.tx() as db:
                s,g,h=self.j.read(db,owner,token);d=self.first_body(s,g,record,turns)
                need(plan_digest==d['plan_digest'] and request['generation']==g and request['packet_hash']==d['packet_hash'],'stage_plan_or_generation_changed')
                need(sorted(request['dependencies'])==sorted(d['dependencies']),'stage_dependencies_changed')
                off=d['offset'];end=day(d['period']['end']);start=day(d['period']['start'])
                # Half-open current bucket; a midnight deadline exactly at end is allowed.
                z=datetime.combine(end,datetime.min.time(),tzinfo=timezone(timedelta(minutes=off)))
                a=datetime.combine(start,datetime.min.time(),tzinfo=timezone(timedelta(minutes=off)))
                need(all(a<=clock(x['release'])<clock(x['deadline'])<=z for x in request['tasks'].values()),'stage_window_outside_bucket')
            # Parent rechecks the generation/basis/packet under one native snapshot, avoiding races.
            out=self.dated_trial(owner,token,turns,d['form'],action,request)
            if out['status']=='DATED_COMPARISON_ONLY':out['goal_plan_digest']=plan_digest;out['future_tasks_excluded']=d['future_tasks_excluded']
            return out
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)

    def goal_export(self,owner,token,record,action):
        try:
            need(action==EXPORT_GOAL,'explicit_goal_export_action_required')
            with self.lock,self.j.tx() as db:
                s,g,h=self.j.read(db,owner,token);r=self.goal_record(s,record);active,_=self.active_reports(r)
                data=dict(schema='local-goal-record25',generation=g,record=record,versions=r['versions'],active_reports=active)
                return safe('GOAL_EXPORT_ONLY',data=data,digest=hashval(data),record_write=False)
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def delete_body(self,s,g,owner,record,plan_digest,report_head):
        r=self.goal_record(s,record);need(r['versions'][-1]['digest']==plan_digest and (r['reports'][-1]['digest'] if r['reports'] else 'GENESIS')==report_head,'stale_goal_delete_scope')
        return norm(dict(owner=owner,generation=g,record=record,plan_digest=plan_digest,report_head=report_head,action=DELETE_GOAL))
    def goal_delete_review(self,owner,token,record,plan_digest,report_head):
        try:
            with self.lock,self.j.tx() as db:
                s,g,h=self.j.read(db,owner,token);b=self.delete_body(s,g,owner,record,plan_digest,report_head)
                return self.issue('goal25delete',b,dict(record=record,action=DELETE_GOAL,warning='仅SQLite当前状态逻辑删除；审计摘要和既有备份/物理残留未验证擦除。'))
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def goal_delete_accept(self,owner,token,nonce,digest,action):
        try:
            with self.lock,self.j.tx(True) as db:
                b=self.take('goal25delete',nonce,digest,owner,action);s,g,h=self.j.read(db,owner,token)
                need(self.delete_body(s,g,owner,b['record'],b['plan_digest'],b['report_head'])==b,'goal_delete_scope_changed')
                s['goals25'].pop(b['record']);s.setdefault('goal25_deleted',[]).append(hashval(b['record']))
                n=self.j.write(db,owner,s,g,h,dict(kind='goal25_delete',record_hash=hashval(b['record']),plan_digest=b['plan_digest'],report_head=b['report_head']))
            self.items.pop(nonce,None)
            return safe('GOAL_LOGICALLY_DELETED',generation=n,record_write=True)
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)
