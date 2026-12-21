"""Bounded, owner-scoped identity / dependency research contract.
No production writes, actual actions, or authority. Identity is explicit, never guessed.
One calendar and one currency/account per joint problem; <=6 incomplete mandatory tasks.
"""
from dataclasses import dataclass
from copy import deepcopy
from hashlib import sha256
import json,re
from psychohistory.decision_joint_schedule import (ScheduleProblem, ScheduleTask, ScheduleMode,
    ScheduleSearchLimit, solve_joint_schedule)

class Blocked(ValueError): pass
def need(condition,reason):
    if not condition: raise Blocked(reason)
def key(x):
    need(isinstance(x,str) and re.fullmatch(r'[A-Za-z0-9_:.]{1,90}',x),'identity_required')
    return x
def integer(x,lo=0,hi=10**12):
    need(type(x) is int and lo<=x<=hi,'exact_bounded_integer_required');return x
def digest(x):
    return sha256(json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
def proof(x):
    need(isinstance(x,str) and 0<len(x.strip())<=200,'explicit_evidence_required');return x

class Registry:
    """Single-process research registry. CAS generation and explicit owner authorization.
    No persistence/concurrency guarantees; a production contract needs same-transaction journal.
    """
    def __init__(self,owner):
        self.owner=key(owner);self.gen=0;self.entities={};self.external={};self.tasks={};self.plans={};self.history={};self.actual={};self.events=[]
    def guard(self,owner,gen,confirmed):
        need(owner==self.owner and confirmed is True,'owner_confirmation_required')
        need(type(gen) is int and gen==self.gen,'stale_registry_generation')
    def event(self,kind,value):
        self.gen+=1;self.events.append({'gen':self.gen,'kind':kind,'value':deepcopy(value)})
    def bind(self,owner,gen,ref,kind,name,namespace,external,evidence,confirmed):
        self.guard(owner,gen,confirmed);key(ref);need(kind in ('account','calendar','task'),'kind')
        ext=(key(namespace),key(external));proof(name);proof(evidence)
        need(ref not in self.entities,'retired_or_duplicate_identity');need(ext not in self.external,'external_identity_already_bound')
        self.entities[ref]={'kind':kind,'name':name,'active':True,'sources':[list(ext)]}
        self.external[ext]=ref;self.event('bind',{'id':ref,'type':kind,'source':ext,'evidence':evidence})
    def attach_source(self,owner,gen,ref,namespace,external,evidence,confirmed):
        self.guard(owner,gen,confirmed);self.active(ref);proof(evidence);ext=(key(namespace),key(external))
        need(ext not in self.external,'external_identity_already_bound')
        self.external[ext]=ref;self.entities[ref]['sources'].append(list(ext));self.event('source',{'id':ref,'source':ext,'evidence':evidence})
    def active(self,ref,kind=None):
        need(ref in self.entities and self.entities[ref]['active'],'unresolved_or_retired_identity')
        need(kind is None or self.entities[ref]['kind']==kind,'identity_kind_mismatch')
        return ref
    def resolve(self,namespace,external,kind):
        ext=(key(namespace),key(external));need(ext in self.external,'unresolved_external_identity')
        return self.active(self.external[ext],kind)
    def retire(self,owner,gen,ref,evidence,confirmed):
        self.guard(owner,gen,confirmed);self.active(ref);proof(evidence)
        self.entities[ref]['active']=False;self.event('retire',{'id':ref,'evidence':evidence})
    def define(self,owner,gen,ref,expected_rev,account,calendar,modes,predecessors,evidence,confirmed):
        self.guard(owner,gen,confirmed);self.active(ref,'task');self.active(account,'account');self.active(calendar,'calendar');proof(evidence)
        old=self.tasks.get(ref);need(type(expected_rev) is int and expected_rev==(old['rev'] if old else 0),'stale_task_revision')
        need(isinstance(predecessors,(list,tuple)) and len(set(predecessors))==len(predecessors) and ref not in predecessors,'invalid_predecessors')
        for p in predecessors:self.active(p,'task');need(p in self.tasks,'unknown_predecessor_definition')
        need(isinstance(modes,(list,tuple)) and 1<=len(modes)<=4,'mode_count')
        normalized=[]
        for m in modes:
            need(set(m)=={'id','release','deadline','duration','cost'},'mode_fields')
            key(m['id']);integer(m['release'],0,12);integer(m['deadline'],m['release'],12)
            integer(m['duration'],1,12);integer(m['cost']);normalized.append(dict(m))
        need(len({m['id'] for m in normalized})==len(normalized),'duplicate_mode')
        task={'rev':expected_rev+1,'account':account,'calendar':calendar,'modes':normalized,'predecessors':sorted(predecessors)}
        all_tasks={**self.tasks,ref:task}
        self.closure([ref],all_tasks)
        self.tasks[ref]=task;self.event('task',{'id':ref,'task':task,'evidence':evidence})
    @staticmethod
    def closure(refs,tasks):
        seen=set();stack=set()
        def visit(ref):
            need(ref in tasks,'unknown_predecessor_definition');need(ref not in stack,'dependency_cycle')
            if ref in seen:return
            stack.add(ref)
            for p in tasks[ref]['predecessors']:visit(p)
            stack.remove(ref);seen.add(ref)
        for ref in refs:visit(ref)
        return sorted(seen)
    def versions(self,refs):
        closure=self.closure(refs,self.tasks)
        for ref in closure:
            self.active(ref,'task');t=self.tasks[ref];self.active(t['account'],'account');self.active(t['calendar'],'calendar')
        return {ref:self.tasks[ref]['rev'] for ref in closure}
    def affected(self,ref):
        return {'tasks':sorted(t for t in self.tasks if ref in self.closure([t],self.tasks)),
                'plans':sorted(p for p,plan in self.plans.items() if ref in plan['versions'])}
    def plan(self,owner,gen,pid,expected_rev,options,evidence,confirmed):
        self.guard(owner,gen,confirmed);key(pid);proof(evidence)
        old=self.plans.get(pid);need(type(expected_rev) is int and expected_rev==(old['rev'] if old else 0),'stale_plan_revision')
        need(isinstance(options,dict) and 1<=len(options)<=12,'explicit_plan_membership_required')
        hist=dict(self.history.get(pid,{}))
        for local,ref in options.items():
            key(local);self.active(ref,'task')
            need(local not in hist or hist[local]==ref,'identity_change_requires_separate_reconciliation')
            hist[local]=ref
        values=self.versions(options.values())
        self.plans[pid]={'rev':expected_rev+1,'options':dict(options),'versions':values}
        self.history[pid]=hist
        self.event('plan',{'id':pid,'plan':self.plans[pid],'evidence':evidence})
    def complete(self,owner,gen,task,actual_ref,finish,evidence,confirmed,*,basis_ref,supersedes=None):
        """Observed completed before or at horizon origin, costs already in resource basis.
        Reconciliation of corrected tasks requires new observation and old observation ID.
        """
        self.guard(owner,gen,confirmed);key(actual_ref);proof(evidence);proof(basis_ref);integer(finish,-10**9,0)
        versions=self.versions([task]);prior=self.actual.get(task)
        need((not prior and supersedes is None) or (prior and supersedes==prior['id']),'explicit_actual_reconciliation_required')
        need(all(e['value'].get('id')!=actual_ref for e in self.events if e['kind']=='actual'),'duplicate_actual_identity')
        for pred in self.tasks[task]['predecessors']:
            observed=self.actual.get(pred)
            need(observed and observed['versions']==self.versions([pred]) and observed['finish']<=finish and observed['basis_ref']==basis_ref,'predecessor_completion_unverified')
        self.actual[task]={'id':actual_ref,'finish':finish,'versions':versions,'source':evidence,'basis_ref':basis_ref,'scope':'OBSERVED_PRIOR_AND_REFLECTED'}
        self.event('actual',self.actual[task])
    def snapshot(self):
        return digest({'owner':self.owner,'gen':self.gen,'events':self.events,'entities':self.entities,'tasks':self.tasks,'plans':self.plans,'actual':self.actual})

def intervals_to_slots(intervals,horizon):
    """Known half-open slot offsets, union occupancy (D PF_TIME_ACCOUNTING).
    Clock occupancy only; no simultaneous task credit.
    """
    integer(horizon,1,12);need(isinstance(intervals,(list,tuple)),'unknown_availability')
    out=set()
    for interval in intervals:
        need(isinstance(interval,(list,tuple)) and len(interval)==2,'invalid_interval')
        lo,hi=interval;integer(lo,0,horizon);integer(hi,lo,horizon);out.update(range(lo,hi))
    return tuple(sorted(out))

def compile_problem(reg,selected,account,calendar,horizon,budget,occupied,*,basis_ref,scope):
    """Selection plan IDs -> explicitly checked revision. One calendar slot at a time.
    Completed predecessor omitted only with exact current observed version & reflected basis.
    """
    need(scope=='NEW_UNRESERVED_OR_RECONCILED_BUNDLE','demand_scope_unknown');proof(basis_ref)
    reg.active(account,'account');reg.active(calendar,'calendar');integer(budget);integer(horizon,1,12)
    need(isinstance(selected,dict) and 1<=len(selected)<=12,'missing_plan_selection')
    roots=set()
    for pid,rev in selected.items():
        p=reg.plans.get(pid);need(p and type(rev) is int and p['rev']==rev,'stale_plan_revision')
        need(p['versions']==reg.versions(p['options'].values()),'stale_plan_dependency_versions')
        roots.update(p['options'].values())
    all_tasks=reg.versions(roots);done=[];pending=[]
    for ref in all_tasks:
        t=reg.tasks[ref];need(t['account']==account and t['calendar']==calendar,'mixed_or_unresolved_resource_identity')
        a=reg.actual.get(ref)
        if a:
            need(a['versions']==reg.versions([ref]) and a['basis_ref']==basis_ref,'actual_completion_requires_reconciliation')
            # A correction to any predecessor observation may change ordering.
            for pred in t['predecessors']:
                p=reg.actual.get(pred)
                need(p and p['versions']==reg.versions([pred]) and p['finish']<=a['finish'],'actual_predecessor_order_unverified')
            done.append(ref)
        else:pending.append(ref)
    need(len(pending)<=6,'bounded_task_count_exceeded')
    tasks=[]
    for i,ref in enumerate(pending):
        t=reg.tasks[ref];modes=[]
        for m in t['modes']:
            need(m['deadline']<=horizon,'task_outside_horizon')
            modes.append(ScheduleMode(m['id'],m['release'],m['deadline'],m['duration'],m['cost'],1<<i))
        tasks.append(ScheduleTask(ref,tuple(modes),tuple(p for p in t['predecessors'] if p not in done)))
    body={'identity_snapshot':reg.snapshot(),'generation':reg.gen,'selected':dict(selected),'versions':all_tasks,
          'account':account,'calendar':calendar,'basis_ref':basis_ref,'done':done,'pending':pending,'scope':scope}
    p=ScheduleProblem(horizon,budget,(1<<len(pending))-1,tuple(tasks),intervals_to_slots(occupied,horizon))
    body['problem']={'horizon':horizon,'budget':budget,'fixed_slots':list(p.fixed_slots),
                     'tasks':[{'id':t.task_id,'predecessors':list(t.predecessors),'modes':[vars(m) for m in t.modes]} for t in p.tasks]}
    return p,body

def evaluate(reg,*args,**kwargs):
    try:p,body=compile_problem(reg,*args,**kwargs)
    except Blocked as e:return {'status':'UNKNOWN','reason':str(e),'authority':'NONE','execution':False}
    try:w=solve_joint_schedule(p)
    except (ValueError,ScheduleSearchLimit) as e:return {'status':'UNKNOWN','reason':type(e).__name__,'authority':'NONE','execution':False}
    return {'status':'FEASIBLE' if w else 'INFEASIBLE','binding':body,'binding_sha256':digest(body),'cost':w.cost if w else None,
            'placements':[vars(x) for x in w.placements] if w else [],'authority':'NONE','execution':False}

def verify_current(reg,result):
    """Read-only staleness check, not a write authorization or atomic cross-store check."""
    b=result.get('binding')
    return bool(b and b['generation']==reg.gen and b['identity_snapshot']==reg.snapshot() and result['binding_sha256']==digest(b))
