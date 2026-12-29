"""PF30 integrated research facade: same SQLite journal, live envelope to residual & joint plans."""
from copy import deepcopy
from product29 import ReconciliationHistory
from product23 import ERR,safe,need,norm,hashval,port
from reconcile29 import transform,ACTION as REPLAN,F
from resource30 import envelope,qualification,check_scope,inject,ACTION,SAVE
from joint28 import draft as joint_draft, confirm as joint_confirm, compare as joint_compare,ACTION as JOINT
from workspace24 import draft
from risk26 import POINT

class LiveResourceHistory(ReconciliationHistory):
    def resource_envelope(self,o,t):
        try:
            with self.lock,self.hub._lock,self.j.tx() as db:
                s,g,h=self.j.read(db,o,t)
                a=qualification(envelope(s,self.hub._clock()));a['generation']=g;return a
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)

    def live_packet(self,s,g,record,turns):
        r=self.replan_packet(s,g,record,turns);p=envelope(s,self.hub._clock())
        # Conflicting/unknown live data may be shown, never consumed as a current capacity.
        pkt=norm(dict(resource=p,reconciliation=r['packet'],generation=g))
        return norm(dict(status='LIVE_REPLAN_DRAFT_ONLY',packet=pkt,packet_hash=hashval(pkt),record_write=False,
            question='这些剩余事项是否都尚未承诺？还有必须保留、尚未登记的资金或时间吗？',
            qualification='EXISTING_NATIVE_OBLIGATIONS_ALREADY_DEDUCTED_NO_NEW_RESOURCE_WRITE'))

    def live_reconciliation_draft(self,o,t,record,turns):
        try:
            with self.lock,self.hub._lock,self.j.tx() as db:
                s,g,h=self.j.read(db,o,t);return self.live_packet(s,g,record,turns)
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)

    def live_preview(self,s,g,record,turns,packet_hash,retire,extra,patches,action):
        need(action==ACTION,'explicit_new_uncommitted_scope_required')
        z=self.live_packet(s,g,record,turns);need(z['packet_hash']==packet_hash,'resource_plan_or_source_snapshot_changed')
        p=z['packet']['resource'];r=z['packet']['reconciliation'];sc=r['proposal']
        check_scope(p,sc,[x['id'] for x in sc['tasks']])
        pp=inject(p,sc['periods'][0]['id'],extra,patches)
        a=transform(r,retire,pp,REPLAN)
        a['qualification']='CONDITIONAL_REMAINDER_WITH_CONFIRMED_SHORT_WINDOW_RESOURCE_BOUNDS_NOT_WHOLE_MONTH_FEASIBILITY'
        a['live_resource']=dict(basis_hash=p['basis_hash'],portfolio_hash=p['portfolio_hash'],as_of=p['as_of'],through=p['through'],
            flow_head=p['flow_head'],new_work_bound=p['new_work_bound'],extra_mandatory=extra,generation=g,
            scope=ACTION,source_hash=r['source_hash'],whole_month_schedule_proven=False)
        a['generation']=g
        return norm(a)

    def live_reconciliation_compare(self,o,t,record,turns,packet_hash,retire,extra,patches,action):
        try:
            with self.lock,self.hub._lock,self.j.tx() as db:
                s,g,h=self.j.read(db,o,t);return self.live_preview(s,g,record,turns,packet_hash,retire,extra,patches,action)
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)

    def live_review_body(self,s,g,o,record,turns,packet_hash,retire,extra,patches,action):
        a=self.live_preview(s,g,record,turns,packet_hash,retire,extra,patches,action)
        need(a['projection']['status']==F,'confirmed_resource_bound_does_not_support_remaining_plan')
        # Use inherited PF25 contract verification, bypass only PF29 ordinary-revision guard:
        # this is the explicitly reviewed equivalent of PF29 reconciliation.
        old=self.goal_record(s,record);prior=len(old['versions'])
        from product28 import CoordinationHistory
        b=CoordinationHistory.plan_body(self,s,g,o,record,prior,turns,a['scenario'],a['chosen'])
        return norm(dict(owner=o,record=record,generation=g,action=SAVE,plan=b,lineage=a['lineage'],resource30=a['live_resource'],
            packet_hash=packet_hash,retire=retire,extra=extra,patches=patches,scope_action=action))

    def live_reconciliation_review(self,o,t,record,turns,packet_hash,retire,extra,patches,action):
        try:
            with self.lock,self.hub._lock,self.j.tx() as db:
                s,g,h=self.j.read(db,o,t);b=self.live_review_body(s,g,o,record,turns,packet_hash,retire,extra,patches,action)
                return self.issue('goal30live',dict(b,ephemeral_turns=deepcopy(turns)),
                    dict(record=record,action=SAVE,revision=b['plan']['prior']+1,resource30=b['resource30'],
                        retired=b['lineage']['retired'],restored=b['lineage']['restored'],scenario=b['plan']['scenario'],
                        projection=b['plan']['projection'],warning='只保存条件计划；资源为当前已报告短视窗口径，无实际支付、预约或成果证明。'))
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)

    def live_reconciliation_accept(self,o,t,nonce,digest,action):
        try:
            with self.lock,self.hub._lock,self.j.tx(True) as db:
                b=self.take('goal30live',nonce,digest,o,action);s,g,h=self.j.read(db,o,t)
                fresh=self.live_review_body(s,g,o,b['record'],b['ephemeral_turns'],b['packet_hash'],b['retire'],b['extra'],b['patches'],b['scope_action'])
                need(fresh=={k:v for k,v in b.items() if k!='ephemeral_turns'},'resource_review_changed')
                p=b['plan'];payload=dict(revision=p['prior']+1,previous=p['previous'],source_hash=p['source_hash'],scenario=p['scenario'],
                    chosen=p['chosen'],projection=p['projection'],saved_at=self.hub._clock().isoformat(),
                    scope='CONDITIONAL_PLAN_FROZEN_BEFORE_FUTURE_REPORTS',reconciliation29=b['lineage'],resource30=b['resource30'])
                row=dict(body=payload,digest=hashval(payload));r=self.goal_record(s,b['record']);r['versions'].append(row)
                n=self.j.write(db,o,s,g,h,dict(kind='goal30_live_reconciliation',record_hash=hashval(b['record']),
                    plan_digest=row['digest'],resource_hash=hashval(b['resource30']),lineage_hash=hashval(b['lineage'])))
            self.items.pop(nonce,None)
            return safe('GOAL_PLAN_SAVED_ONLY',record_write=True,generation=n,revision=payload['revision'],plan_digest=row['digest'],resource30=True,reconciliation29=True)
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)

    def resource_binding_current(self,s,record):
        r=self.goal_record(s,record);b=r['versions'][-1]['body'];z=b.get('resource30')
        if z is None:return None # ordinary conditional plan, no native capacity evidence
        try:
            p=envelope(s,self.hub._clock())
            return p['fresh'] and p['new_work_bound'] is not None and p['portfolio_hash']==z['portfolio_hash'] and p['basis_hash']==z['basis_hash'] and p['flow_head']==z['flow_head']
        except ERR:return False

    def progress_body(self,s,record):
        a=super().progress_body(s,record);v=self.resource_binding_current(s,record)
        a['live_resource_binding_current']=v
        if v is False:a['current_projection_live']=False
        return a

    def first_body(self,s,g,record,turns):
        need(self.resource_binding_current(s,record) is not False,'resource_basis_changed_replan_required')
        return super().first_body(s,g,record,turns)

    def plan_inputs(self,s,records):
        a=super().plan_inputs(s,records)
        for p in a:
            if self.resource_binding_current(s,p['record']) is False:p['reconciliation_required']=True
        return a

    def saved_goal_risk(self,o,t,record,plan_digest,profile,action,model=POINT):
        try:
            with self.lock,self.hub._lock:
                with self.j.tx() as db:
                    s,g,h=self.j.read(db,o,t);need(self.resource_binding_current(s,record) is not False,'resource_basis_changed_replan_required')
                a=super().saved_goal_risk(o,t,record,plan_digest,profile,action,model)
                need(a['status']=='UNKNOWN' or a['generation']==g,'risk_basis_changed');return a
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)

    def live_joint_packet(self,s,g,turns,records):
        plans=self.plan_inputs(s,records);p=envelope(s,self.hub._clock())
        j=joint_draft(plans,g,draft(turns)['source_hash'])
        packet=norm(dict(resource=p,joint=j['packet'],generation=g))
        return norm(dict(status='LIVE_JOINT_DRAFT_ONLY',packet=packet,packet_hash=hashval(packet),record_write=False,
            possible_shared_tasks=j['possible_shared_tasks'],question='确认这些均为新增事项，并补充共同未登记的必须资金和时间。'))

    def live_coordination_draft(self,o,t,turns,records):
        try:
            with self.lock,self.hub._lock,self.j.tx() as db:
                s,g,h=self.j.read(db,o,t);return self.live_joint_packet(s,g,turns,records)
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)

    def live_coordination_compare(self,o,t,turns,records,packet_hash,extra,patches,shared,action):
        try:
            need(action==ACTION,'explicit_new_uncommitted_scope_required')
            with self.lock,self.hub._lock,self.j.tx() as db:
                s,g,h=self.j.read(db,o,t);d=self.live_joint_packet(s,g,turns,records)
                need(d['packet_hash']==packet_hash,'resource_joint_or_source_snapshot_changed')
                plans=self.plan_inputs(s,records);p=d['packet']['resource']
                for x in plans:
                    sc=x['scenario'];ids=[k for v in sc['paths'] if v['id'] in x['chosen'] for k in v['tasks']]
                    check_scope(p,sc,ids)
                f=joint_confirm(d['packet']['joint'],inject(p,None,extra,patches,joint=True),shared,JOINT)
                a=joint_compare(plans,f);a.update(confirmed=f,generation=g,resource30=p,qualification='JOINT_CONDITIONAL_SHORT_WINDOW_NOT_ACCOUNT_OR_CALENDAR_WITNESS')
                return norm(a)
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)
