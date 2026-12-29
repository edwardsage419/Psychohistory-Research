"""Goal-current-stage bridge into the single PF15–22 research resource journal.
The adapter uses typed sources, immutable links, exact existing solver and explicit confirmation.
"""
from copy import deepcopy
from product31 import ProductWindowHistory
from product23 import ERR,safe,need,norm,hashval,clock,port
from workspace24 import exact
from portfolio import CANCEL
from gateway22 import remaining20
from product25 import OBS_ACTION
from reconcile29 import latest_task_reports
from risk26 import POINT
from action32 import (TYPE,SOURCE_PREFIX,SCOPE,RESERVE,FEEDBACK,typed_sources,action_rows,action_summary,
                      draft_packet,stage_source,source_problem,latest_head,minute,settlement_packet,settlement_request)

class ActionHistory(ProductWindowHistory):
    def selected_actions(self,s,record):return action_summary(s,record,self.goal_record(s,record))
    # Deny old native forecast operations for this explicit typed-source namespace.
    def select_body(self,s,g,owner,record,prior,binding,chosen,action):
        need(isinstance(record,str) and not record.startswith(SOURCE_PREFIX),'typed_goal_source_not_native_forecast')
        return super().select_body(s,g,owner,record,prior,binding,chosen,action)
    def observation_body(self,s,g,owner,record,rev,prior,kind,obs,values,at,evidence):
        need(isinstance(record,str) and not record.startswith(SOURCE_PREFIX),'typed_goal_source_feedback_through_goal_and_settlement')
        return super().observation_body(s,g,owner,record,rev,prior,kind,obs,values,at,evidence)
    def source_descriptor(self,s,owner,entry):
        record=entry.get('record','') if isinstance(entry,dict) else ''
        if not isinstance(record,str) or not record.startswith(SOURCE_PREFIX):
            if isinstance(entry,dict) and isinstance(entry.get('tasks'),dict):
                need(not any(isinstance(x,str) and x.startswith('gt32:') for x in entry['tasks'].values()),'typed_goal_task_namespace_reserved')
            return super().source_descriptor(s,owner,entry)
        rows=[(key,x,h) for key,x,h in typed_sources(s) if key==record]
        need(len(rows)==1,'typed_source_not_found');_,f,h=rows[0]
        # Only the ephemeral source created within our candidate transaction may be admitted.
        # A persisted source already has a bundle, including after cancellation/settlement.
        need(f['bundle'] not in port(s)['bundles'] and entry==f['selection'],'typed_source_already_admitted_or_mapping_changed')
        r=self.goal_record(s,f['record']);need(r['versions'][-1]['digest']==f['plan_digest'] and latest_head(r)==f['report_head'],'typed_source_goal_changed')
        problem=source_problem(s,f)
        return norm(dict(**entry,problem=problem,forecast_hash=h))
    def plan_body(self,s,g,owner,record,prior,turns,scenario,chosen):
        if record in s.get('goals25',{}):
            a=self.selected_actions(s,record)
            need(not a['active'] and not a['rows'],'linked_action_use_remaining_plan_reconciliation')
        return super().plan_body(s,g,owner,record,prior,turns,scenario,chosen)
    def replan_packet(self,s,g,record,turns):
        a=self.selected_actions(s,record);need(not a['active'],'active_goal_action_requires_settlement_or_release_before_replan')
        ev=self.live_evidence(s,record)
        # A completed ledger task cannot be silently scheduled again. Stop needs a new explicit task scope.
        need(not a['stopped_or_unknown'],'stopped_or_unresolved_action_requires_distinct_scope')
        need(set(a['all_complete_tasks'])<={x['task'] for x in ev['candidates']},'confirm_linked_completion_before_replan')
        return super().replan_packet(s,g,record,turns)
    def first_body(self,s,g,record,turns):
        need(not self.selected_actions(s,record)['blocks_current_trial'],'existing_action_or_terminal_task_requires_progress_or_reconciliation')
        return super().first_body(s,g,record,turns)
    def plan_inputs(self,s,records):
        q=super().plan_inputs(s,records)
        for x in q:
            if self.selected_actions(s,x['record'])['blocks_current_trial']:x['reconciliation_required']=True
        return q
    def saved_goal_risk(self,o,t,record,plan_digest,profile,action,model=POINT):
        try:
            with self.lock,self.hub._lock:
                with self.j.tx() as db:
                    s,g,h=self.j.read(db,o,t);need(not self.selected_actions(s,record)['blocks_current_trial'],'linked_action_requires_reconciliation_before_saved_risk')
                a=super().saved_goal_risk(o,t,record,plan_digest,profile,action,model)
                need(a['status']=='UNKNOWN' or a['generation']==g,'risk_snapshot_changed');return a
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def delete_body(self,s,g,owner,record,plan_digest,report_head):
        need(not typed_sources(s,record),'linked_action_history_requires_separate_privacy_deletion_protocol')
        return super().delete_body(s,g,owner,record,plan_digest,report_head)
    def progress_body(self,s,record):
        a=super().progress_body(s,record);z=self.selected_actions(s,record)
        a['action32']=z
        if z['blocks_current_trial']:a['current_projection_live']=False
        return a
    def home_body(self,s,g):
        a=super().home_body(s,g)
        for x in a['packet']['goals']:
            z=self.selected_actions(s,x['record']);x['action32']={k:z[k] for k in ('active_count','terminal_current_count','complete_count','blocks_current_trial')}
        a['packet_hash']=hashval(a['packet']);return a

    def action_packet(self,s,g,record,turns):
        st=self.first_body(s,g,record,turns)
        r=self.goal_record(s,record);return draft_packet(s,g,record,r,st,self.hub._clock())
    def goal_action_draft(self,o,t,record,turns):
        try:
            with self.lock,self.hub._lock,self.j.tx() as db:
                s,g,h=self.j.read(db,o,t);return self.action_packet(s,g,record,turns)
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)

    def action_body(self,s,g,o,record,turns,packet_hash,mapping,scope_action):
        q=self.action_packet(s,g,record,turns);need(q['packet_hash']==packet_hash,'goal_action_source_or_resource_changed')
        z=q['packet'];key,src,problem=stage_source(s,z,mapping,scope_action,self.hub._clock())
        f=deepcopy(s);need(key not in f['records'],'typed_source_identity_already_used')
        # Compatibility slot for PF16/17 frozen hash checks only. Explicit type and reserved prefix prevent native forecast impersonation.
        f['records'][key]=dict(record_type=TYPE,session=['TYPED_SOURCE_ONLY',key],versions=[dict(forecast=src,forecast_hash=hashval(src),observations=[])])
        pb=self.portfolio_body(f,g,o,src['bundle'],[src['selection']])
        b=norm(dict(owner=o,generation=g,record=record,action=RESERVE,packet_hash=packet_hash,mapping=mapping,scope_action=scope_action,
            source_id=key,source=src,portfolio=pb,review_minute=minute(self.hub._clock())))
        return b,f
    def goal_action_review(self,o,t,record,turns,packet_hash,mapping,action):
        try:
            with self.lock,self.hub._lock,self.j.tx() as db:
                s,g,h=self.j.read(db,o,t);b,f=self.action_body(s,g,o,record,turns,packet_hash,mapping,action);r=b['portfolio']['result']
                if r['status']!='FEASIBLE':return safe('GOAL_ACTION_NOT_RESERVED',comparison=r,record_write=False)
                return self.issue('goalaction32',dict(b,ephemeral_turns=deepcopy(turns)),dict(action=RESERVE,record=record,bundle=b['source']['bundle'],
                    generation=g,review_minute=b['review_minute'],currency=port(s)['basis']['currency'],tasks=b['source']['tasks'],placements=r['placements'],caps=r['caps'],
                    warning='仅本地研究预留；当前具体账户和时间已核对。未执行付款、预约或外部行动。'))
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def goal_action_accept(self,o,t,nonce,digest,action):
        try:
            with self.lock,self.hub._lock,self.j.tx(True) as db:
                b=self.take('goalaction32',nonce,digest,o,action);s,g,h=self.j.read(db,o,t)
                fresh,f=self.action_body(s,g,o,b['record'],b['ephemeral_turns'],b['packet_hash'],b['mapping'],b['scope_action'])
                need(fresh=={k:v for k,v in b.items() if k!='ephemeral_turns'} and b['portfolio']['result']['status']=='FEASIBLE','goal_action_review_changed')
                src=b['source'];ent=src['selection'];p=port(f)
                ds=[self.source_descriptor(f,o,ent)];pb=b['portfolio'];need([x['forecast_hash'] for x in ds]==pb['source_hashes'],'typed_source_hash_changed')
                p['bindings'][ent['record']]={k:ent[k] for k in ('tasks','accounts','events')}
                p['bundles'][src['bundle']]=dict(status='HELD',selection=[ent],placements=pb['result']['placements'],basis_hash=pb['basis_hash'],
                    source_hashes=pb['source_hashes'],review_digest=hashval(b),source_snapshot=dict(descriptors=ds,digest=hashval(ds),method='TYPED_GOAL_STAGE_ATOMIC_CAPTURE'))
                check=remaining20(f);need(check['status'] in ('CONSISTENT','CONSISTENT_WITH_FUTURE_COMMITMENTS'),'post_reservation_consistency_required')
                need(port(s)['basis']==p['basis'] and s.get('goals25')==f.get('goals25'),'reservation_must_not_change_reported_basis_or_plan')
                n=self.j.write(db,o,f,g,h,dict(kind='goal_action32_reserve',source_hash=hashval(src),bundle=src['bundle'],plan_digest=src['plan_digest'],review_hash=hashval(b)))
            self.items.pop(nonce,None)
            return safe('GOAL_ACTION_RESERVED_ONLY',generation=n,record=b['record'],bundle=src['bundle'],record_write=True,local_reservation_write=True,
                        preview=pb['result']['placements'],no_external_action=True)
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)

    def goal_action_status(self,o,t,record):
        try:
            with self.lock,self.hub._lock,self.j.tx() as db:
                s,g,h=self.j.read(db,o,t);r=self.goal_record(s,record);z=action_summary(s,record,r)
                return safe('GOAL_ACTION_STATUS_ONLY',generation=g,record=record,plan_digest=r['versions'][-1]['digest'],
                    summary=z,basis_as_of=(port(s).get('basis') or {}).get('as_of'),observed_at=minute(self.hub._clock()),record_write=False)
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def cancel_body(self,s,g,owner,bundle):
        for _,src,_ in typed_sources(s):
            if src['bundle']!=bundle:continue
            r=self.goal_record(s,src['record']);active,_=self.active_reports(r)
            ids={x['task'] for x in src['tasks']}
            need(not any(x['body']['revision']==src['revision'] and ids&set(x['body']['report']['completed_tasks'] or [])
                for x in active.values()),'goal_reported_completion_requires_actual_reconciliation_not_release')
        return super().cancel_body(s,g,owner,bundle)
    def goal_action_cancel_review(self,o,t,record,bundle):
        try:
            with self.lock,self.hub._lock,self.j.tx() as db:
                s,g,h=self.j.read(db,o,t);need(any(x['bundle']==bundle and x['status']=='HELD' for x in self.selected_actions(s,record)['rows']),'selected_goal_active_bundle_required')
                b=self.cancel_body(s,g,o,bundle)
                return self.issue('cancel15',b,dict(action=CANCEL,generation=g,review_minute=minute(self.hub._clock()),bundle=bundle,placements=b['placements'],
                    warning='仅释放明确尚未使用的研究预留；如已开始或有实际报告，必须先核销。'))
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)

    def goal_action_settlement_draft(self,o,t,record,bundle,task):
        try:
            with self.lock,self.hub._lock,self.j.tx() as db:
                s,g,h=self.j.read(db,o,t);r=self.goal_record(s,record)
                return settlement_packet(s,g,record,r,bundle,task,self.hub._clock())
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def goal_action_settlement_review(self,o,t,record,bundle,task,packet_hash,report,action):
        try:
            from gateway22 import ADVANCE
            with self.lock,self.hub._lock,self.j.tx() as db:
                s,g,h=self.j.read(db,o,t);r=self.goal_record(s,record);q=settlement_packet(s,g,record,r,bundle,task,self.hub._clock())
                need(q['packet_hash']==packet_hash,'settlement_packet_or_cutoff_changed')
                req=settlement_request(s,q['packet'],packet_hash,report,action)
                body,f=self.advance_body(s,g,o,req)
                # Reuse exact inherited advance17 accept/transaction; do not implement cash/work accounting again.
                return self.issue('advance17',body,dict(action=ADVANCE,generation=g,review_minute=minute(self.hub._clock()),
                    record=record,bundle=bundle,task=task,currency=port(s)['basis']['currency'],report=report,cash_delta=body['result']['cash_delta'],remaining_status=body['result']['status'],
                    warning='仅记录本人明确报告的实际支付、工时及剩余承诺，不生成支付、账户操作或目标成果。'))
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)

    def feedback_packet(self,s,g,record,goal,observed_at=None):
        r=self.goal_record(s,record);v=r['versions'][-1];b=v['body'];sc=b['scenario'];gs={x['id']:x for x in sc['goals']}
        need(goal in gs,'explicit_goal_metric_required')
        paths=[x for x in sc['paths'] if x['id'] in b['chosen'] and x['goal']==goal]
        need(len(paths)==1,'explicit_selected_goal_path_required');path=paths[0]
        linked=[x for row in action_rows(s,record,r) if row['plan_digest']==v['digest'] for x in row['tasks']
                if x['status']=='COMPLETE' and x['task'] in path['tasks']]
        active,_=self.active_reports(r);last=latest_task_reports(active).get((b['revision'],goal))
        previous=[] if last is None else last['body']['report']['completed_tasks']
        known={x['task'] for x in linked};need(known-set(previous),'no_new_linked_completion_for_current_goal_revision')
        cumulative=sorted(known|set(previous))
        now=self.hub._clock();at=now.isoformat() if observed_at is None else observed_at
        when=clock(at)
        need(when<=now and when>=max(clock(x['completion_receipt']['reported_at']) for x in linked),'attestation_time_outside_reported_evidence')
        if last is not None:need(when>clock(last['body']['report']['observed_at']),'same_or_older_task_report_requires_correction')
        # The time displayed at draft is frozen through review and accept; no live-clock equality required.
        z=norm(dict(record=record,goal=goal,revision=b['revision'],plan_digest=v['digest'],report_head=latest_head(r),generation=g,
            observed_at=at,metric=gs[goal]['metric'],unit=gs[goal]['unit'],completed_tasks=cumulative,
            prior_self_report=None if last is None else last['digest'],linked_completion=[x['completion_receipt'] for x in linked],
            task_labels={x['id']:x['label'] for x in sc['tasks'] if x['id'] in cumulative},actual_value=None,qualification='CUMULATIVE_TASK_REPORT_REQUIRES_EXPLICIT_OWNER_CONFIRMATION_NO_OUTCOME_INFERENCE'))
        return dict(status='GOAL_ACTION_FEEDBACK_DRAFT_ONLY',packet=z,packet_hash=hashval(z),
            question='是否确认这些任务已完成？仅保存本人累计任务状态，目标成果数量仍未知。',record_write=False)
    def goal_action_feedback_draft(self,o,t,record,goal):
        try:
            with self.lock,self.hub._lock,self.j.tx() as db:
                s,g,h=self.j.read(db,o,t);return self.feedback_packet(s,g,record,goal)
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def feedback_body32(self,s,g,o,record,goal,packet_hash,completed_tasks,observed_at,action):
        need(action==FEEDBACK and isinstance(observed_at,str),'explicit_linked_completion_confirmation_required')
        q=self.feedback_packet(s,g,record,goal,observed_at);z=q['packet'];need(q['packet_hash']==packet_hash,'completion_source_or_goal_changed')
        need(isinstance(completed_tasks,list) and sorted(completed_tasks)==z['completed_tasks'],'explicit_cumulative_task_list_confirmation_required')
        report=dict(goal=goal,metric=z['metric'],unit=z['unit'],observed_at=z['observed_at'],value=None,completed_tasks=z['completed_tasks'],effort_record_ids=[])
        oid='goalobs32:'+hashval(z)[:36]
        obs=self.obs_body(s,g,o,record,z['revision'],'add',oid,'GENESIS',report)
        return norm(dict(owner=o,generation=g,record=record,goal=goal,packet_hash=packet_hash,completed_tasks=completed_tasks,action=FEEDBACK,
            obs=obs,linked=z['linked_completion'],prior_self_report=z['prior_self_report'],observed_at=observed_at,task_labels=z['task_labels']))
    def goal_action_feedback_review(self,o,t,record,goal,packet_hash,completed_tasks,observed_at,action):
        try:
            with self.lock,self.hub._lock,self.j.tx() as db:
                s,g,h=self.j.read(db,o,t);b=self.feedback_body32(s,g,o,record,goal,packet_hash,completed_tasks,observed_at,action)
                return self.issue('goalactionfeedback32',b,dict(action=FEEDBACK,generation=g,record=record,
                    report=b['obs']['payload'],linked=b['linked'],task_labels=b['task_labels'],warning='仅保存本人报告的任务完成状态及冻结核销来源；不修改实际账本，不推断目标成果或效果。'))
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def goal_action_feedback_accept(self,o,t,nonce,digest,action):
        try:
            with self.lock,self.hub._lock,self.j.tx(True) as db:
                b=self.take('goalactionfeedback32',nonce,digest,o,action);s,g,h=self.j.read(db,o,t)
                fresh=self.feedback_body32(s,g,o,b['record'],b['goal'],b['packet_hash'],b['completed_tasks'],b['observed_at'],b['action'])
                need(fresh==b,'linked_completion_review_changed')
                ob=b['obs'];r=self.goal_record(s,b['record']);rr=r['reports'];prev=latest_head(r)
                body=dict(sequence=len(rr)+1,previous=prev,revision=ob['revision'],plan_digest=ob['plan_digest'],kind='add',id=ob['id'],
                    prior_report='GENESIS',report=ob['payload'],accepted_at=self.hub._clock().isoformat(),
                    action32=dict(completion_receipts=b['linked'],prior_self_report=b['prior_self_report'],scope='CONFIRMED_LINKED_TASK_STATUS_ONLY'))
                row=dict(body=body,digest=hashval(body));rr.append(row)
                n=self.j.write(db,o,s,g,h,dict(kind='goal_action32_feedback',record_hash=hashval(b['record']),report_digest=row['digest']))
            self.items.pop(nonce,None)
            return safe('GOAL_OUTCOME_REPORTED_ONLY',generation=n,record_write=True,report_digest=row['digest'],linked_action_completion=True)
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)
