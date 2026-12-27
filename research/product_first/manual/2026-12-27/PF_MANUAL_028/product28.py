"""Authenticated local read-only coordination plus review-bound evidence prefill."""
from product26 import KnowledgeRiskHistory
from product25 import localdate
from product23 import ERR,safe,need,hashval,norm
from workspace24 import FORM_SCOPE,FORM_ACTION,draft,exact
from product24 import DATED_ACTION
from goal25 import day,DIMS
from joint28 import draft as joint_draft, confirm as joint_confirm, compare, ACTION,STAGE_ACTION
from prefill28 import propose

class CoordinationHistory(KnowledgeRiskHistory):
    def plan_inputs(self,s,records):
        need(isinstance(records,list) and 2<=len(records)<=3 and len(set(records))==len(records),'two_or_three_distinct_saved_records')
        result=[]
        for rec in records:
            r=self.goal_record(s,rec);v=r['versions'][-1];b=v['body'];sc=b['scenario'];self.check_date(sc)
            active,_=self.active_reports(r);ids={k for p in sc['paths'] if p['id'] in b['chosen'] for k in p['tasks']}
            # Completion reports must be reconciled with existing plans, not silently rescheduled or deducted.
            completed={k for x in active.values() for k in (x['body']['report']['completed_tasks'] or [])}
            result.append(dict(record=rec,revision=b['revision'],plan_digest=v['digest'],report_head=r['reports'][-1]['digest'] if r['reports'] else 'GENESIS',
                               scenario=sc,chosen=b['chosen'],reconciliation_required=bool(completed&ids)))
        return result
    def goal_menu(self,o,t):
        try:
            with self.lock,self.j.tx() as db:
                s,g,h=self.j.read(db,o,t);rows=[]
                keys=sorted(s.get('goals25',{}));need(len(keys)<=128,'bounded_local_goal_menu')
                for k in keys:
                    r=self.goal_record(s,k);v=r['versions'][-1];b=v['body'];rows.append(dict(record=k,revision=b['revision'],goals=[x['label'] for x in b['scenario']['goals']],plan_digest=v['digest']))
                return safe('GOAL_MENU_ONLY',records=rows,generation=g,record_write=False)
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def coordination_draft(self,o,t,turns,records):
        try:
            with self.lock,self.hub._lock,self.j.tx() as db:
                s,g,h=self.j.read(db,o,t);plans=self.plan_inputs(s,records)
                return joint_draft(plans,g,draft(turns)['source_hash'])
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def joint_body(self,s,g,turns,records,packet_hash,patches,shared,action):
        plans=self.plan_inputs(s,records);d=joint_draft(plans,g,draft(turns)['source_hash'])
        need(d['packet_hash']==packet_hash,'joint_packet_or_generation_changed')
        f=joint_confirm(d['packet'],patches,shared,action);return f,compare(plans,f)
    def coordination_compare(self,o,t,turns,records,packet_hash,patches,shared,action):
        try:
            with self.lock,self.hub._lock,self.j.tx() as db:
                s,g,h=self.j.read(db,o,t);f,a=self.joint_body(s,g,turns,records,packet_hash,patches,shared,action)
                a['confirmed']=f;a['generation']=g;return a
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def stage_body(self,f,a,group,turns):
        need(isinstance(group,list) and len(set(group))==len(group) and len(group)>=1,'explicit_group_required')
        row=next((x for x in a['rows'] if set(x['records'])==set(group)),None)
        need(row and row['status']=='FEASIBLE_UNDER_DECLARED_COMMON_AND_PLAN_CAPS','joint_group_not_feasible')
        ids=[x['task'] for x in row['witness'] if x['period']==0]
        need(1<=len(ids)<=6,'current_joint_stage_requires_bounded_nonempty_new_tasks')
        nodes=a['nodes'];p=f['periods'][0];items=[dict(id=k,label=nodes[k]['label'],cash_minor=nodes[k]['cash_minor'],minutes=nodes[k]['minutes']) for k in ids]
        deps=[[z,k] for k in ids for z in nodes[k]['predecessors']];need(all(z in ids for z,k in deps),'stage_predecessor_outside_current_bucket')
        form=dict(scope=FORM_SCOPE,source_hash=draft(turns)['source_hash'],period='明确的当前试算窗口',currency=f['currency'],dimensions=list(DIMS),
                  capacity=p['capacity'],mandatory=p['mandatory'],items=items,pending_cash_minor=None)
        return norm(dict(status='JOINT_STAGE_DRAFT_ONLY',generation=f['generation'],confirmed_hash=hashval(f),group=sorted(group),form=form,
                         dependencies=deps,packet_hash=hashval(form),period=p,timezone_offset_minutes=f['timezone_offset_minutes'],
                         source_task_refs=[dict(id=x['task'],references=x['refs']) for x in row['witness'] if x['period']==0],
                         future_tasks_excluded=[x['task'] for x in row['witness'] if x['period']!=0],record_write=False))
    def coordination_stage(self,o,t,turns,records,packet_hash,patches,shared,action,group):
        try:
            with self.lock,self.hub._lock:
                with self.j.tx() as db:
                    s,g,h=self.j.read(db,o,t);f,a=self.joint_body(s,g,turns,records,packet_hash,patches,shared,action)
                    st=self.stage_body(f,a,group,turns)
                dc=self.date_context(o,t);need(dc['status']=='DATE_CONTEXT_ONLY' and dc['generation']==g,'fresh_joint_stage_basis_required')
                st['date_context']=dc;st['stage_hash']=hashval(st);return st
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def coordination_stage_trial(self,o,t,turns,records,packet_hash,patches,shared,action,group,stage_hash,mapping,stage_action):
        try:
            need(stage_action==STAGE_ACTION,'explicit_new_uncommitted_joint_tasks_required')
            with self.lock,self.hub._lock:
                st=self.coordination_stage(o,t,turns,records,packet_hash,patches,shared,action,group)
                need(st['status']=='JOINT_STAGE_DRAFT_ONLY' and st['stage_hash']==stage_hash,'joint_stage_or_basis_changed')
                from datetime import datetime,timedelta,timezone
                from gateway22 import clock
                p=st['period'];zone=timezone(timedelta(minutes=st['timezone_offset_minutes']))
                lo=datetime.combine(day(p['start']),datetime.min.time(),tzinfo=zone);hi=datetime.combine(day(p['end']),datetime.min.time(),tzinfo=zone)
                need(isinstance(mapping,dict) and all(lo<=clock(x['release'])<clock(x['deadline'])<=hi for x in mapping.values()),'mapping_outside_current_joint_period')
                dc=st['date_context'];req=dict(packet_hash=st['packet_hash'],generation=dc['generation'],basis_hash=dc['basis_hash'],tasks=mapping,dependencies=st['dependencies'],
                                              options=[[x['id'] for x in st['form']['items']]])
                a=self.dated_trial(o,t,turns,st['form'],DATED_ACTION,req)
                if a['status']=='DATED_COMPARISON_ONLY':
                    a['joint_scope']=st['group'];a['future_tasks_excluded']=st['future_tasks_excluded'];a['conditional_whole_plan_only']=True
                return a
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def resource_prefill(self,o,t,turns):
        try:
            with self.lock,self.j.tx() as db:self.j.read(db,o,t);return propose(turns)
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def outcome_prefill(self,o,t,record,goal):
        try:
            with self.lock,self.j.tx() as db:
                s,g,h=self.j.read(db,o,t);r=self.goal_record(s,record);v=r['versions'][-1];b=v['body'];goals={x['id']:x for x in b['scenario']['goals']};z=goals[goal]
                chosen=next(x for x in b['scenario']['paths'] if x['goal']==goal and x['id'] in b['chosen'])
                packet=norm(dict(generation=g,record=record,revision=b['revision'],plan_digest=v['digest'],report_head=r['reports'][-1]['digest'] if r['reports'] else 'GENESIS',
                            goal=goal,metric=z['metric'],unit=z['unit'],target=z['target'],selected_tasks=chosen['tasks'],actual=None))
                return safe('OUTCOME_PREFILL_ONLY',packet=packet,packet_hash=hashval(packet),question='实际观察到的成果数值或已完成任务是什么？',record_write=False)
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def outcome_prefill_review(self,o,t,packet,packet_hash,obs_id,observed_at,value,completed_tasks,effort_record_ids):
        try:
            with self.lock,self.hub._lock:
                fresh=self.outcome_prefill(o,t,packet['record'],packet['goal'])
                need(fresh['status']=='OUTCOME_PREFILL_ONLY' and fresh['packet']==packet and fresh['packet_hash']==packet_hash,'outcome_packet_or_revision_changed')
                report=dict(goal=packet['goal'],metric=packet['metric'],unit=packet['unit'],observed_at=observed_at,value=value,completed_tasks=completed_tasks,effort_record_ids=effort_record_ids)
                a=self.outcome_review(o,t,packet['record'],packet['revision'],'add',obs_id,'GENESIS',report)
                if a['status']=='REVIEW_REQUIRED':
                    nonce=a['challenge'];body=self.items[nonce]['body']
                    if body['generation']!=packet['generation']:
                        self.items.pop(nonce,None);raise ValueError('outcome_generation_changed_during_review')
                return a
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)
