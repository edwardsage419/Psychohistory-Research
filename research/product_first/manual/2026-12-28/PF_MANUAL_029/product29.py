"""Authenticated residual-plan revision and goal-seed bridge on PF28."""
from copy import deepcopy
from product28 import CoordinationHistory
from product25 import localdate
from product23 import ERR,safe,need,hashval,norm
from workspace24 import FORM_SCOPE,draft
from goal25 import day,DIMS,ACTION as GOAL_ACTION
from reconcile29 import evidence,make_packet,transform,SAVE,F
from seed29 import propose,select,compile_scenario,ACTION as SEED_ACTION
from risk26 import POINT

class ReconciliationHistory(CoordinationHistory):
    def live_evidence(self,s,record):
        r=self.goal_record(s,record);b=r['versions'][-1]['body'];active,_=self.active_reports(r)
        return evidence(r,b,active)
    def plan_body(self,state,g,owner,record,prior,turns,scenario,chosen):
        # Ordinary revisions cannot discard completion provenance.
        if record in state.get('goals25',{}):
            r=self.goal_record(state,record);b=r['versions'][-1]['body'];ev=self.live_evidence(state,record)
            need(not b.get('reconciliation29') and not ev['requires_reconciliation'],'use_explicit_remaining_plan_reconciliation')
        return super().plan_body(state,g,owner,record,prior,turns,scenario,chosen)
    def replan_packet(self,s,g,record,turns):
        r=self.goal_record(s,record);active,_=self.active_reports(r);sc=r['versions'][-1]['body']['scenario']
        asof=localdate(self.hub._clock(),sc['timezone_offset_minutes']).isoformat()
        return make_packet(record,r,active,g,asof,turns)
    def reconciliation_draft(self,o,t,record,turns):
        try:
            with self.lock,self.hub._lock,self.j.tx() as db:
                s,g,h=self.j.read(db,o,t);return self.replan_packet(s,g,record,turns)
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def preview_body(self,s,g,record,turns,packet_hash,retire,patches,action):
        a=self.replan_packet(s,g,record,turns);need(a['packet_hash']==packet_hash,'reconciliation_snapshot_changed')
        return transform(a['packet'],retire,patches,action)
    def reconciliation_compare(self,o,t,record,turns,packet_hash,retire,patches,action):
        try:
            with self.lock,self.hub._lock,self.j.tx() as db:
                s,g,h=self.j.read(db,o,t);a=self.preview_body(s,g,record,turns,packet_hash,retire,patches,action);a['generation']=g;return a
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def review_body29(self,s,g,o,record,turns,packet_hash,retire,patches,scope_action):
        a=self.preview_body(s,g,record,turns,packet_hash,retire,patches,scope_action);need(a['projection']['status']==F,'remaining_plan_not_feasible')
        old=self.goal_record(s,record);prior=len(old['versions'])
        # Inherited goal contract/version/solver guard, without the ordinary-path lineage gate.
        b=super().plan_body(s,g,o,record,prior,turns,a['scenario'],a['chosen'])
        return norm(dict(plan=b,lineage=a['lineage'],packet_hash=packet_hash,retire=retire,patches=patches,scope_action=scope_action,
                         owner=o,action=SAVE,record=record,generation=g))
    def reconciliation_review(self,o,t,record,turns,packet_hash,retire,patches,action):
        try:
            with self.lock,self.hub._lock,self.j.tx() as db:
                s,g,h=self.j.read(db,o,t);b=self.review_body29(s,g,o,record,turns,packet_hash,retire,patches,action)
                return self.issue('goal29reconcile',dict(b,ephemeral_turns=deepcopy(turns)),
                    dict(record=record,action=SAVE,revision=b['plan']['prior']+1,retired=b['lineage']['retired'],restored=b['lineage']['restored'],
                         scenario=b['plan']['scenario'],projection=b['plan']['projection'],
                         warning='只保存剩余计划和本人报告证据。没有自动扣减支出、释放预留、确认退款或证明实际成果。'))
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def reconciliation_accept(self,o,t,nonce,digest,action):
        try:
            with self.lock,self.hub._lock,self.j.tx(True) as db:
                b=self.take('goal29reconcile',nonce,digest,o,action);s,g,h=self.j.read(db,o,t)
                fresh=self.review_body29(s,g,o,b['record'],b['ephemeral_turns'],b['packet_hash'],b['retire'],b['patches'],b['scope_action'])
                need(fresh=={k:v for k,v in b.items() if k!='ephemeral_turns'},'reconciliation_review_changed')
                p=b['plan'];payload=dict(revision=p['prior']+1,previous=p['previous'],source_hash=p['source_hash'],scenario=p['scenario'],
                    chosen=p['chosen'],projection=p['projection'],saved_at=self.hub._clock().isoformat(),
                    scope='CONDITIONAL_PLAN_FROZEN_BEFORE_FUTURE_REPORTS',reconciliation29=b['lineage'])
                row=dict(body=payload,digest=hashval(payload));r=self.goal_record(s,b['record']);r['versions'].append(row)
                n=self.j.write(db,o,s,g,h,dict(kind='goal29_reconciliation',record_hash=hashval(b['record']),plan_digest=row['digest'],lineage_hash=hashval(b['lineage'])))
            self.items.pop(nonce,None)
            return safe('GOAL_PLAN_SAVED_ONLY',generation=n,record_write=True,revision=payload['revision'],plan_digest=row['digest'],reconciliation29=True)
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def progress_body(self,s,record):
        a=super().progress_body(s,record);ev=self.live_evidence(s,record)
        a['reconciliation29']={k:ev[k] for k in ('requires_reconciliation','newly_reported','invalid_retired','conflicts')}
        r=self.goal_record(s,record);sc=r['versions'][-1]['body']['scenario'];a['current_projection_date_current']=day(sc['as_of'])==localdate(self.hub._clock(),sc['timezone_offset_minutes'])
        a['current_projection_live']=not ev['requires_reconciliation'] and a['current_projection_date_current']
        return a
    def plan_inputs(self,s,records):
        a=super().plan_inputs(s,records)
        for p in a:
            r=self.goal_record(s,p['record']);b=r['versions'][-1]['body'];ev=self.live_evidence(s,p['record'])
            # Reconciled tasks have version-bound evidence; no stale union across historical revisions.
            p['reconciliation_required']=ev['requires_reconciliation'] if b.get('reconciliation29') else p['reconciliation_required'] or ev['requires_reconciliation']
        return a
    def first_body(self,s,g,record,turns):
        r=self.goal_record(s,record);v=r['versions'][-1];b=v['body'];ev=self.live_evidence(s,record)
        need(not ev['requires_reconciliation'],'task_report_or_retirement_evidence_requires_reconciliation')
        if not b.get('reconciliation29'):return super().first_body(s,g,record,turns)
        sc=b['scenario'];p=sc['periods'][0];need(day(sc['as_of'])==localdate(self.hub._clock(),sc['timezone_offset_minutes']),'refresh_goal_scenario_before_current_trial')
        ids=set(b['projection']['current_tasks']);need(1<=len(ids)<=6,'current_stage_requires_bounded_nonempty_tasks')
        ts=[t for t in sc['tasks'] if t['id'] in ids];deps=[[pred,t['id']] for t in ts for pred in t['predecessors']]
        need(all(a in ids for a,z in deps),'current_stage_missing_predecessor')
        f=dict(scope=FORM_SCOPE,source_hash=draft(turns)['source_hash'],period='明确的当前试算窗口',currency=sc['currency'],dimensions=list(DIMS),
             capacity=p['capacity'],mandatory=p['mandatory'],items=[dict(id=t['id'],label=t['label'],cash_minor=t['cash_minor'],minutes=t['minutes']) for t in ts],pending_cash_minor=None)
        return norm(dict(status='CURRENT_STAGE_DRAFT_ONLY',generation=g,plan_digest=v['digest'],packet_hash=hashval(f),form=f,dependencies=deps,period=p,offset=sc['timezone_offset_minutes'],
                         future_tasks_excluded=[x['task'] for x in b['projection']['witness'] if x['kind']=='FUTURE_ASSUMPTION'],record_write=False))
    def saved_goal_risk(self,o,t,record,plan_digest,profile,action,model=POINT):
        try:
            with self.lock,self.hub._lock:
                with self.j.tx() as db:
                    s,g,h=self.j.read(db,o,t);need(not self.live_evidence(s,record)['requires_reconciliation'],'reconciliation_required_before_saved_risk')
                a=super().saved_goal_risk(o,t,record,plan_digest,profile,action,model)
                need(a['status']=='UNKNOWN' or a['generation']==g,'risk_basis_changed');return a
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def goal_seed(self,o,t,turns,offset):
        try:
            with self.lock,self.hub._lock,self.j.tx() as db:
                self.j.read(db,o,t);return propose(turns,localdate(self.hub._clock(),offset).isoformat(),offset)
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def goal_seed_select(self,o,t,turns,offset,packet_hash,choice,action):
        try:
            with self.lock,self.hub._lock,self.j.tx() as db:
                self.j.read(db,o,t);z=propose(turns,localdate(self.hub._clock(),offset).isoformat(),offset)
                need(z['packet_hash']==packet_hash,'seed_source_or_date_changed');return select(z['packet'],choice,action)
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def goal_seed_compare(self,o,t,turns,packet,currency,period_amounts,tasks,paths,action):
        try:
            with self.lock,self.hub._lock:
                with self.j.tx() as db:
                    self.j.read(db,o,t);need(packet['source_hash']==draft(turns)['source_hash'] and packet['as_of']==localdate(self.hub._clock(),packet['timezone_offset_minutes']).isoformat(),'seed_source_or_date_changed')
                    fresh=propose(turns,packet['as_of'],packet['timezone_offset_minutes'])
                    choice=dict(date_id=packet['selected_date']['id'],count_id=packet['selected_count']['id'],deadline_mode=packet['deadline_mode'],
                                goal_label=packet['goal']['label'],metric=packet['goal']['metric'])
                    need(select(fresh['packet'],choice,SEED_ACTION)['packet']==packet,'seed_candidate_receipt_mismatch')
                    sc=compile_scenario(packet,currency,period_amounts,tasks,paths,action)
                a=self.plan_compare(o,t,turns,sc,GOAL_ACTION)
                if a['status']=='GOAL_COMPARISON_ONLY':a['scenario']=sc;a['seed_receipt']=dict(source_hash=packet['source_hash'],selected_date=packet['selected_date'],selected_count=packet['selected_count'],deadline_mode=packet['deadline_mode'])
                return a
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)
