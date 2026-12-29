"""Single authenticated snapshot home and source-bound new-item resource comparison."""
from product30 import LiveResourceHistory
from product23 import ERR,safe,need,norm,hashval,clock
from product24 import DATED_ACTION
from workspace24 import exact
from intake31 import packet,confirmed,NATIVE_ACTION
from resource30 import envelope,qualification

class ProductWindowHistory(LiveResourceHistory):
    def home_body(self,s,g):
        now=self.hub._clock().replace(second=0,microsecond=0)
        try:r=qualification(envelope(s,now))
        except ERR:r=safe('RESOURCE_UNKNOWN',record_write=False)
        rows=[];keys=sorted(s.get('goals25',{}));need(len(keys)<=128,'bounded_goal_menu')
        for k in keys:
            gr=self.goal_record(s,k);b=gr['versions'][-1]['body'];p=self.progress_body(s,k)
            rows.append(dict(record=k,revision=p['revision'],plan_digest=p['plan_digest'],report_head=p['report_head'],
                labels=[x['label'] for x in b['scenario']['goals']],observations=p['active_outcome_reports'],
                outcomes=[dict(goal=x['goal'],last_observed_value=x['last_observed_value'],last_observed_at=x['last_observed_at'],unit=x['unit']) for x in p['goals']],
                projection_current=p['current_projection_live'],resource_binding_current=p['live_resource_binding_current'],
                needs_reconciliation=p['reconciliation29']['requires_reconciliation']))
        keys=sorted(s.get('retro23',{}));need(len(keys)<=1024,'bounded_retro_menu')
        retro=[self.retro_current(s,k) for k in keys]
        need(self.hub._clock().replace(second=0,microsecond=0)==now,'home_clock_changed_refresh')
        home=norm(dict(generation=g,resource=r,goals=rows,feedback=dict(active_count=sum(not x['withdrawn'] for x in retro),
            withdrawn_count=sum(x['withdrawn'] for x in retro)),no_automatic_selection=True))
        return safe('DECISION_HOME_ONLY',packet=home,packet_hash=hashval(home),record_write=False)

    def decision_home(self,o,t):
        try:
            with self.lock,self.hub._lock,self.j.tx() as db:
                s,g,h=self.j.read(db,o,t);return self.home_body(s,g)
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)

    def home_goal(self,o,t,packet_hash,record):
        try:
            with self.lock,self.hub._lock,self.j.tx() as db:
                s,g,h=self.j.read(db,o,t);d=self.home_body(s,g)
                need(d['packet_hash']==packet_hash,'home_changed_refresh')
                need(record in {x['record'] for x in d['packet']['goals']},'explicit_current_goal_selection_required')
                return safe('GOAL_PROGRESS_ONLY',generation=g,progress=self.progress_body(s,record),record_write=False)
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)

    def home_feedback(self,o,t,packet_hash):
        try:
            with self.lock,self.hub._lock,self.j.tx() as db:
                s,g,h=self.j.read(db,o,t);d=self.home_body(s,g);need(d['packet_hash']==packet_hash,'home_changed_refresh')
                rows=[self.retro_current(s,k) for k in sorted(s.get('retro23',{}))]
                return safe('RECORDS_ONLY',generation=g,records={r['record']:r for r in rows if not r['withdrawn']},
                    withdrawn_count=sum(r['withdrawn'] for r in rows),record_write=False)
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)

    def live_intake(self,o,t,turns):
        try:
            with self.lock,self.hub._lock,self.j.tx() as db:
                s,g,h=self.j.read(db,o,t);return packet(s,g,turns,self.hub._clock())
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)

    def live_intake_confirm(self,o,t,turns,packet_hash,extra,patches,action,preferences=None):
        try:
            with self.lock,self.hub._lock,self.j.tx() as db:
                s,g,h=self.j.read(db,o,t);return confirmed(s,g,turns,self.hub._clock(),packet_hash,extra,patches,action,preferences)
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)

    def live_intake_native(self,o,t,turns,params,comparison_hash,mapping,dependencies,options,action):
        try:
            need(action==NATIVE_ACTION,'explicit_native_read_only_confirmation')
            exact(params,'packet_hash extra patches action preferences')
            with self.lock,self.hub._lock:
                with self.j.tx() as db:
                    s,g,h=self.j.read(db,o,t);q=confirmed(s,g,turns,self.hub._clock(),**params)
                    need(hashval(q)==comparison_hash,'comparison_or_resource_changed')
                    # A separate, unlocated mandatory amount cannot be certified by aggregate-only deduction.
                    need(q['native_eligible'],'native_requires_both_known_dimensions_and_no_unallocated_extra_obligation')
                    f=q['confirmed_form'];end=clock(q['window']['calculation_through'])
                    need(isinstance(mapping,dict) and all(clock(v['deadline'])<=end for v in mapping.values()),'mapping_outside_observed_period')
                    req=dict(packet_hash=hashval(f),generation=g,basis_hash=q['basis_hash'],tasks=mapping,dependencies=dependencies,options=options)
                # Existing native solver rechecks basis and generation inside its own transaction.
                a=self.dated_trial(o,t,turns,f,DATED_ACTION,req,params['preferences'])
                if a['status']=='DATED_COMPARISON_ONLY':
                    a['intake_comparison_hash']=comparison_hash;a['qualification']='CURRENT_LISTED_TASKS_ONLY_NO_RESERVATION'
                return a
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)
