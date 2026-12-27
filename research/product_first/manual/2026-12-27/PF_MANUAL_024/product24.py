"""PF24: scoped user confirmation, dated read-only native solve, and record lifecycle."""
from copy import deepcopy
from datetime import timedelta,timezone
from product23 import ProductHistory, ERR, safe, port, hashval, need, norm, clock
from gateway22 import month_active, local_projection, active, overdue_status, terminal_tasks
from portfolio import core_basis, solve_group, mandatory_events
from dated_accounts import compile_problem
from workspace24 import draft,trial,form_check,preference,aggregate,exact,val,DIM,FORM_ACTION
from decision_history import integer,label

DATED_ACTION='确认账户、时间窗口及依赖仅供只读试算，现有承诺保持不变'
LIFE_ACTIONS={'correct':'确认更正该条本人报告的历史记录','withdraw':'确认撤回该条历史记录，不再用于复盘','delete':'确认删除该条历史记录及其研究修订内容'}
EXPORT_ACTION='仅导出本人当前有效历史记录至本地调用方'
def period_end_caps(now,offset,kind):
    d=now.astimezone(timezone(timedelta(minutes=offset)));mid=d.replace(hour=0,minute=0,second=0,microsecond=0)
    if kind=='今天':return mid+timedelta(days=1)
    if kind=='本周':return mid+timedelta(days=7-mid.weekday())
    if kind=='本月':
        return mid.replace(year=mid.year+(mid.month==12),month=1 if mid.month==12 else mid.month+1,day=1)
    return None

class WorkspaceHistory(ProductHistory):
    def workspace_draft(self,owner,token,turns):
        try:
            with self.lock,self.j.tx() as db:
                self.j.read(db,owner,token);return draft(turns)
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def workspace_trial(self,owner,token,turns,form,action,preferences=None):
        try:
            with self.lock,self.j.tx() as db:
                self.j.read(db,owner,token);a=trial(turns,form,action)
                a['preference']=preference(a['rows'],[x['id'] for x in form['items']],preferences)
                if a['question'] is None:a['question']=a['preference'].get('question')
                return a
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def date_context(self,owner,token):
        try:
            with self.lock,self.hub._lock,self.j.tx() as db:
                s,g,h=self.j.read(db,owner,token);p=port(s);need(month_active(p),'monthly_basis_required')
                self.guard(s);need(not overdue_status(p)['active'],'known_overdue_mandatory_payment_blocks_new_commitments');b=p['basis'];need(clock(b['as_of'])==self.hub._clock().replace(second=0,microsecond=0),'fresh_basis_required')
                return safe('DATE_CONTEXT_ONLY',generation=g,basis_hash=hashval(b),as_of=b['as_of'],through=b['through'],currency=b['currency'],
                    accounts=sorted(b['accounts']),calendar=b['calendar'],step=b['step'],available=b['available'],occupied=b['occupied'],record_write=False)
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def dated_trial(self,owner,token,turns,form,action,request,preferences=None):
        """Calls native PF15/PF22 resource solver against one current authorized month snapshot.
        Structured proposal is NOT a native saved forecast, and cannot reserve.
        """
        try:
            f=form_check(turns,form,FORM_ACTION);need(action==DATED_ACTION,'separate_date_confirmation_required')
            exact(request,'packet_hash generation basis_hash tasks dependencies options')
            need(request['packet_hash']==hashval(f),'packet_changed')
            with self.lock,self.hub._lock,self.j.tx() as db:
                s,g,h=self.j.read(db,owner,token);p=port(s);need(month_active(p),'monthly_basis_required')
                self.guard(s);need(not overdue_status(p)['active'],'known_overdue_mandatory_payment_blocks_new_commitments');b=p['basis'];need(clock(b['as_of'])==self.hub._clock().replace(second=0,microsecond=0),'fresh_basis_required')
                need(request['generation']==g and request['basis_hash']==hashval(b),'basis_or_generation_changed')
                virtual,scheduled,future,r=local_projection(s)
                need(f['currency']==b['currency'],'explicit_native_currency_match_required');need(set(f['dimensions'])==set(DIM),'both_native_dimensions_required')
                # The user-confirmed net budget constrains NEW items; existing holds stay under native basis.
                need(all(f[k][d] is not None for d in DIM for k in ('capacity','mandatory')),'confirm_new_item_allowance')
                ids={x['id'] for x in f['items']};items={x['id']:x for x in f['items']}
                need(isinstance(request['tasks'],dict) and set(request['tasks'])==ids,'exact_task_mapping')
                need(not ids&({v['placement']['task'] for v in active(s).values()}|terminal_tasks(p)),'existing_or_terminal_task_identity_requires_reconciliation')
                offset=p['current_budget20']['anchor']['budget']['offset_minutes']
                end=period_end_caps(self.hub._clock(),offset,f['period'])
                taskdefs={}
                for k,a in request['tasks'].items():
                    exact(a,'account release deadline')
                    need(a['account'] in virtual['accounts'],'account_unknown')
                    v=items[k];need(v['cash_minor'] is not None and v['minutes'] is not None,'unknown_task_resource')
                    need(v['minutes']>0 and v['minutes']%virtual['step']==0,'bounded_nonzero_native_grid_duration')
                    start,finish=clock(a['release']),clock(a['deadline'])
                    need(clock(virtual['as_of'])<=start<finish<=clock(virtual['through']) and (end is None or finish<=end),'window_outside_confirmed_period_or_basis')
                    taskdefs[k]=dict(account=a['account'],minor=v['cash_minor'],minutes=v['minutes'],release=a['release'],deadline=a['deadline'],pay_at='START',scope='NEW_UNCOMMITTED_TASK')
                deps=request['dependencies'];need(isinstance(deps,list) and len(deps)<=15,'dependency_limit')
                need(all(isinstance(e,list) and len(e)==2 and e[0] in ids and e[1] in ids and e[0]!=e[1] for e in deps),'invalid_dependency')
                need(len(set(tuple(e) for e in deps))==len(deps),'duplicate_dependencies')
                # PF11 compile_problem uses dependent, predecessor orientation.
                globalp=core_basis(virtual);globalp.update(tasks=taskdefs,dependencies=[[z,a] for a,z in deps]);compile_problem(globalp)
                choices=request['options'];need(isinstance(choices,list) and 1<=len(choices)<=12,'bounded_option_groups')
                need(all(isinstance(a,list) and len(a)==len(set(a)) and set(a)<=ids for a in choices),'invalid_option_set')
                need(len(set(tuple(sorted(a)) for a in choices))==len(choices),'duplicate_option_group')
                net={k:f['capacity'][k]-f['mandatory'][k] for k in DIM}
                virtual['cash_cap']=min(virtual['cash_cap'],sum(x['minor'] for x in scheduled)+max(0,net['cash_minor']))
                virtual['time_cap']=min(virtual['time_cap'],sum(x['minutes'] for x in scheduled)+max(0,net['minutes']))
                rows=[]
                for chosen in choices:
                    keys=set(chosen);base=aggregate(f,chosen)
                    if base['status']!='FEASIBLE_FOR_LISTED_TOTALS':
                        rows.append(dict(tasks=chosen,status='INFEASIBLE' if base['status']=='INSUFFICIENT' else 'UNKNOWN',reason='confirmed_listed_total_gate',aggregate=base));continue
                    if any(z in keys and a not in keys for a,z in deps):
                        rows.append(dict(tasks=chosen,status='INFEASIBLE',reason='required_predecessor_not_selected'));continue
                    if not keys:
                        # No new tasks; do not certify existing resources just by omitting all additions.
                        rows.append(dict(tasks=chosen,status='NOT_EVALUATED',reason='no_new_task_request'));continue
                    pp=core_basis(virtual);pp.update(tasks={k:taskdefs[k] for k in sorted(keys)},dependencies=[[z,a] for a,z in deps if a in keys and z in keys])
                    desc=dict(problem=pp,tasks={k:k for k in keys},accounts={k:k for k in pp['accounts']},events={k:k for k in mandatory_events(pp)})
                    solved=solve_group(virtual,[desc],scheduled)
                    rows.append(dict(tasks=chosen,status=solved['status'],reason=solved['reason'],native_result=solved))
                # Ranking cannot ignore options not evaluated: complete list across all subsets, up to 64.
                from itertools import combinations
                missing=[list(c) for n in range(len(ids)+1) for c in combinations(sorted(ids),n) if list(c) not in [sorted(x) for x in choices]]
                prefrows=rows+[dict(tasks=x,status='NOT_EVALUATED') for x in missing]
                return safe('DATED_COMPARISON_ONLY',generation=g,basis_hash=hashval(b),packet_hash=hashval(f),rows=rows,
                    preference=preference(prefrows,sorted(ids),preferences),whole_period_schedule_proven=False,
                    scope='NEW_ITEMS_ONLY_WITH_EXISTING_NATIVE_OBLIGATIONS',selected=None,record_write=False)
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)

    def retro_body(self,s,g,owner,record,turns):
        need(hashval(record) not in s.get('retro24_deleted',[]),'deleted_identity_not_reused')
        return super().retro_body(s,g,owner,record,turns)
    def retro_current(self,s,record):
        old=s.get('retro23',{}).get(record);need(old and hashval(old['value'])==old['digest'],'record_missing_or_integrity')
        revisions=s.get('retro24',{}).get(record,[])
        previous=old['digest'];value=deepcopy(old['value']);withdrawn=False
        for i,row in enumerate(revisions,1):
            body=row['body'];need(row['digest']==hashval(body) and body['previous']==previous and body['revision']==i,'revision_integrity')
            need(not withdrawn,'withdrawn_record_cannot_be_corrected')
            if body['kind']=='correct':
                value=deepcopy(body['value'])
            elif body['kind']=='withdraw':withdrawn=True
            else:raise ValueError('bad_history_kind')
            previous=row['digest']
        return dict(record=record,version=len(revisions)+1,digest=previous,value=value,withdrawn=withdrawn)
    def life_body(self,s,g,owner,record,prior,kind,change):
        need(kind in LIFE_ACTIONS,'unknown_lifecycle_action');current=self.retro_current(s,record)
        need(prior==current['digest'],'stale_record_revision')
        need(kind=='delete' or not current['withdrawn'],'withdrawn_record_requires_delete')
        value=None
        if kind=='correct':
            exact(change,'observed_minutes outcome')
            integer(change['observed_minutes'],0,10**9)
            outcome=change['outcome']
            if outcome is not None:
                exact(outcome,'metric count unit');label(outcome['metric']);label(outcome['unit']);integer(outcome['count'],0,10**9)
            value=deepcopy(current['value']);value['observed_minutes']=change['observed_minutes'];value['delta_minutes']=value['observed_minutes']-value['planned_minutes']
            value['learning_outcome']=deepcopy(outcome);value['causal_improvement']=None;value['counterfactual']=None
            value['quantity_evidence']=value['quantity_evidence'][:1]
            value['observation_evidence']='EXPLICIT_OWNER_REPORTED_CORRECTION'
            value['prospectively_frozen']=False
        else:need(change is None,'no_payload_for_withdraw_or_delete')
        return norm(dict(owner=owner,generation=g,record=record,prior=prior,kind=kind,change=change,value=value,
            action=LIFE_ACTIONS[kind],version=current['version']+1))
    def life_review(self,owner,token,record,prior,kind,change=None):
        try:
            with self.lock,self.hub._lock,self.j.tx() as db:
                s,g,h=self.j.read(db,owner,token);b=self.life_body(s,g,owner,record,prior,kind,change)
                return self.issue('retro24life',b,dict(record=record,action=b['action'],kind=kind,value=b['value'],
                  storage_note='删除仅为本研究记录及修订逻辑清除；既有审计摘要、备份或SQLite残留未验证物理擦除。'))
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def life_accept(self,owner,token,nonce,digest,action):
        try:
            with self.lock,self.hub._lock,self.j.tx(True) as db:
                b=self.take('retro24life',nonce,digest,owner,action);s,g,h=self.j.read(db,owner,token)
                fresh=self.life_body(s,g,owner,b['record'],b['prior'],b['kind'],b['change']);need(fresh==b,'generation_or_record_changed')
                record=b['record'];kind=b['kind']
                if kind=='delete':
                    s['retro23'].pop(record);s.get('retro24',{}).pop(record,None)
                    s.setdefault('retro24_deleted',[]).append(hashval(record))
                    status='RETRO_LOGICALLY_DELETED'
                    event=dict(kind='retro24_delete',record_hash=hashval(record),previous_digest=b['prior'])
                else:
                    body=dict(kind=kind,previous=b['prior'],revision=b['version']-1,value=b['value'],accepted_at=self.hub._clock().isoformat())
                    row=dict(body=body,digest=hashval(body));s.setdefault('retro24',{}).setdefault(record,[]).append(row)
                    status='RETRO_CORRECTED_REPORTED_ONLY' if kind=='correct' else 'RETRO_WITHDRAWN'
                    event=dict(kind='retro24_'+kind,record_hash=hashval(record),revision_digest=row['digest'])
                n=self.j.write(db,owner,s,g,h,event)
            self.items.pop(nonce,None)
            return safe(status,generation=n,record_write=True,record=record)
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def retrospective_records(self,owner,token):
        try:
            with self.lock,self.j.tx() as db:
                s,g,h=self.j.read(db,owner,token);rows=[self.retro_current(s,k) for k in sorted(s.get('retro23',{}))]
                return safe('RECORDS_ONLY',generation=g,records={r['record']:r for r in rows if not r['withdrawn']},
                    withdrawn_count=sum(r['withdrawn'] for r in rows),record_write=False)
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def retro_export(self,owner,token,action):
        if action!=EXPORT_ACTION:return safe('UNKNOWN',reason='explicit_export_action_required',record_write=False)
        r=self.retrospective_records(owner,token)
        if r['status']!='RECORDS_ONLY':return r
        data=dict(schema='local-retrospective-records24',generation=r['generation'],records=r['records'])
        return safe('EXPORT_ONLY',data=data,digest=hashval(data),record_write=False)
    def retro_summary(self,owner,token):
        a=self.retrospective_records(owner,token)
        if a['status']!='RECORDS_ONLY':return a
        groups={}
        for r in a['records'].values():groups.setdefault(r['value']['subject'],[]).append(r['value'])
        ans=[]
        for subject,rows in sorted(groups.items()):
            rows=sorted(rows,key=lambda r:(r['start'],r['end_exclusive']))
            overlap=any(x['end_exclusive']>y['start'] for x,y in zip(rows,rows[1:]))
            mixed_zone=len({x['timezone_offset'] for x in rows})>1
            totals=None if overlap or mixed_zone else dict(planned_minutes=sum(x['planned_minutes'] for x in rows),observed_minutes=sum(x['observed_minutes'] for x in rows))
            if totals:totals['delta_minutes']=totals['observed_minutes']-totals['planned_minutes']
            ans.append(dict(subject=subject,records=len(rows),overlap=overlap,mixed_timezone_offsets=mixed_zone,totals=totals,periods=[dict(start=x['start'],end_exclusive=x['end_exclusive'],
                planned_minutes=x['planned_minutes'],observed_minutes=x['observed_minutes'],learning_outcome=x['learning_outcome']) for x in rows],causal_improvement=None))
        return safe('DESCRIPTIVE_REVIEW_ONLY',generation=a['generation'],groups=ans,record_write=False)
