"""Product-first research kernel, not production code or a language parser.
Integer minor units and minutes; finite declared horizons. Read-only trial.
Manual evidence annotation is explicit; candidate semantics have no ledger authority.
"""
from dataclasses import dataclass, replace, asdict
from hashlib import sha256
from itertools import combinations
import json


def digest(obj):
    return sha256(json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


@dataclass(frozen=True)
class Anchor:
    text: str
    start: int
    end: int
    literal: str
    text_hash: str
    @classmethod
    def make(cls, text, literal, start=None):
        if start is None:
            if text.count(literal) != 1:
                raise ValueError('anchor occurrence not unique')
            start=text.index(literal)
        return cls(text,start,start+len(literal),literal,sha256(text.encode()).hexdigest())
    def valid(self):
        return (0<=self.start<self.end<=len(self.text) and
                self.text[self.start:self.end]==self.literal and
                self.text_hash==sha256(self.text.encode()).hexdigest())


@dataclass(frozen=True, order=True)
class Pool:
    owner: str
    key: str
    unit: str
    kind: str                  # cash carries forward; time expires per bucket
    def __post_init__(self):
        if not all(isinstance(x,str) and x for x in (self.owner,self.key,self.unit)) or self.kind not in ('cash','time'):
            raise ValueError('unresolved owner, pool, unit or resource kind')
        if self.kind=='time' and self.unit!='min': raise ValueError('time must be integer minutes')


@dataclass(frozen=True)
class Fact:
    id: str
    role: str                  # opening, capacity, received, pending, committed, demand
    pool: Pool
    bucket: int
    low: int
    high: int | None
    anchor: Anchor
    version: int=0
    plan: str | None=None
    # Received is usable only when the declared event is explicitly after opening.
    verified_after_opening: bool=False
    def __post_init__(self):
        if not self.id or self.role not in ('opening','capacity','received','pending','committed','demand'):
            raise ValueError('bad role or identity')
        if type(self.bucket) is not int or self.bucket<0 or type(self.version) is not int or self.version<0:
            raise ValueError('bad bucket or version')
        if type(self.low) is not int or self.low<0 or (self.high is not None and (type(self.high) is not int or self.high<self.low)):
            raise ValueError('bad integer bounds')
        if not self.anchor.valid(): raise ValueError('invalid source anchor')
        if self.pool.kind=='cash' and self.role=='capacity' or self.pool.kind=='time' and self.role in ('opening','received','pending'):
            raise ValueError('role outside resource kind')
        if (self.role=='demand')!=(self.plan is not None) or (self.plan is not None and not self.plan):
            raise ValueError('candidate demand must have plan, only demand may have plan')
        if self.verified_after_opening and self.role!='received': raise ValueError('invalid receipt flag')
        if self.role=='opening' and self.bucket!=0: raise ValueError('opening at bucket zero only')


@dataclass(frozen=True)
class Snapshot:
    facts: tuple[Fact,...]
    horizon: int
    revision: int=0
    context: str='actual_trial' # still provisional; cannot mutate ledger
    parent: str | None=None
    def __post_init__(self):
        if type(self.horizon) is not int or not 1<=self.horizon<=24 or self.context not in ('actual_trial','hypothesis'):
            raise ValueError('unsupported horizon/context')
        if type(self.revision) is not int or self.revision<0: raise ValueError('bad revision')
        if type(self.facts) is not tuple: raise ValueError('immutable facts required')
        seen={}
        for f in self.facts:
            if f.bucket>=self.horizon: raise ValueError('outside horizon')
            if f.id in seen: raise ValueError('duplicate identity; deduplicate upstream by proven event identity')
            seen[f.id]=f
        slots=set()
        for f in self.facts:
            if f.role in ('opening','capacity'):
                slot=(f.pool,f.bucket,f.role)
                if slot in slots: raise ValueError('multiple competing balances/capacities; use alternative worlds')
                slots.add(slot)
    @property
    def fingerprint(self): return digest(asdict(self))
    def change(self, expected, target, revised):
        if expected!=self.fingerprint: raise ValueError('stale revision')
        before=next((f for f in self.facts if f.id==target),None)
        if before is None or revised.id!=target or revised.version!=before.version+1:
            raise ValueError('invalid revision lineage')
        if (before.role,before.pool,before.bucket,before.plan,before.verified_after_opening)!=(revised.role,revised.pool,revised.bucket,revised.plan,revised.verified_after_opening):
            raise ValueError('identity/scope change requires explicit new interpretation')
        return Snapshot(tuple(revised if f.id==target else f for f in self.facts),self.horizon,self.revision+1,self.context,self.fingerprint)
    def hypothetical(self):
        return Snapshot(self.facts,self.horizon,self.revision,'hypothesis',self.fingerprint)


def evaluate(state, selected):
    """Conditional trial: all listed candidate actions happen, no action is executed.
    Opening is pre-event cash. Incoming cash never usable before verified receipt.
    Cash within-bucket ordering must be resolved upstream (use smaller buckets).
    Bounds assume independent intervals. Missing capacity is [0, unknown].
    """
    selected=frozenset(selected)
    plans={f.plan for f in state.facts if f.plan}
    if not selected<=plans: raise ValueError('unknown plan')
    facts=[f for f in state.facts if f.role!='demand' or f.plan in selected]
    rows=[]
    def total(fs):
        return sum(f.low for f in fs), None if any(f.high is None for f in fs) else sum(f.high for f in fs)
    for pool in sorted({f.pool for f in facts}):
        fs=[f for f in facts if f.pool==pool]
        for b in range(state.horizon):
            window=[f for f in fs if f.bucket<=b] if pool.kind=='cash' else [f for f in fs if f.bucket==b]
            if not window: continue
            need=[f for f in window if f.role in ('committed','demand')]
            if not need: continue # no constraint to certify
            base_role='opening' if pool.kind=='cash' else 'capacity'
            base=[f for f in window if f.role==base_role]
            available=base+[f for f in window if f.role=='received' and f.verified_after_opening]
            alo,ahi=total(available)
            if not base: ahi=None
            dlo,dhi=total(need)
            lo=None if dhi is None else alo-dhi
            hi=None if ahi is None else ahi-dlo
            status='FEASIBLE' if lo is not None and lo>=0 else 'INSUFFICIENT' if hi is not None and hi<0 else 'UNKNOWN'
            rows.append({'pool':asdict(pool),'bucket':b,'available':[alo,ahi],'required':[dlo,dhi],
                         'slack':[lo,hi],'status':status,'sources':[f.id for f in available+need],
                         'excluded':[f.id for f in window if f.role=='pending' or (f.role=='received' and not f.verified_after_opening)],
                         'missing_opening_or_capacity':not base})
    status='INSUFFICIENT' if any(r['status']=='INSUFFICIENT' for r in rows) else 'UNKNOWN' if not rows or any(r['status']=='UNKNOWN' for r in rows) else 'FEASIBLE'
    return {'status':status,'rows':rows,'selected':sorted(selected),'fingerprint':state.fingerprint,
            'context':state.context,'ledger_write':False,'authority':'NONE'}


def compare(state):
    """List inclusion-maximal guaranteed feasible subsets without user weights."""
    plans=sorted({f.plan for f in state.facts if f.plan})
    if len(plans)>10: raise ValueError('enumeration bounded to 10 plans')
    variants=[evaluate(state,c) for k in range(len(plans)+1) for c in combinations(plans,k)]
    safe=[frozenset(v['selected']) for v in variants if v['status']=='FEASIBLE']
    maximal=sorted([sorted(s) for s in safe if not any(s<t for t in safe)])
    return {'maximal_guaranteed_feasible':maximal,'variants':variants,'chosen':None}


def consensus(worlds, selected):
    """Alternative plausible interpretations, no probability or hidden weights."""
    results=[evaluate(w,selected) for w in worlds]
    if not results: return {'status':'CONFLICT','clarification':'which premise is valid?','results':[]}
    statuses={r['status'] for r in results}
    if len(statuses)==1 and 'UNKNOWN' not in statuses:
        return {'status':next(iter(statuses)),'clarification':None,'results':results}
    return {'status':'UNKNOWN','clarification':'resolve resource capacity/demand interpretation' if len(statuses)>1 else 'missing amount or capacity; ask only if conclusion would change', 'results':results}


@dataclass(frozen=True)
class FrozenPlan:
    plan_id: str
    period: str
    minutes: int
    anchor: Anchor
    def __post_init__(self):
        if not self.plan_id or not self.period or type(self.minutes) is not int or self.minutes<0 or not self.anchor.valid():
            raise ValueError('invalid frozen plan')
    @property
    def fingerprint(self): return digest(asdict(self))


@dataclass(frozen=True)
class Observation:
    plan_id: str
    period: str
    minutes: int
    anchor: Anchor
    completed: int|None=None
    def __post_init__(self):
        if not self.plan_id or not self.period or type(self.minutes) is not int or self.minutes<0 or not self.anchor.valid():
            raise ValueError('invalid observation')
        if self.completed is not None and (type(self.completed) is not int or self.completed<0): raise ValueError('invalid output count')


def feedback(plan, observed):
    if (plan.plan_id,plan.period)!=(observed.plan_id,observed.period): raise ValueError('period or plan mismatch')
    return {'plan_fingerprint':plan.fingerprint,'observation_fingerprint':digest(asdict(observed)),
            'planned_minutes':plan.minutes,'observed_minutes':observed.minutes,'difference_minutes':observed.minutes-plan.minutes,
            'completed':observed.completed,'learning_outcome':'UNKNOWN','causal_improvement':'UNKNOWN',
            'unobserved_counterfactual':'UNKNOWN','ledger_write':False,'authorization_required':True}
