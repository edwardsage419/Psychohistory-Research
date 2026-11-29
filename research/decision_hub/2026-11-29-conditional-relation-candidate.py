"""Research-only bounded condition grammar and exact correlated support check."""
from dataclasses import dataclass
from decimal import Decimal as D
from hashlib import sha256
from itertools import product
from polarity_composition_candidate import parse as atom_parse
import operator

VERSION='conditional-relation/1'
OPS={'<':operator.lt,'<=':operator.le,'>':operator.gt,'>=':operator.ge}
@dataclass(frozen=True)
class Atom:
    span: tuple
    metric: str
    unit: str
    threshold: D
    relation: str
    modality: str
@dataclass(frozen=True)
class Rule:
    raw_hash: str
    guard: tuple
    effect: tuple
    authority: str='NONE'

def parse(raw):
    if type(raw) is not str or not 1<=len(raw)<=400 or not raw.startswith('如果'):
        return None
    # Explicit grammar: one condition, explicit delimiter, grouped mixed logic.
    end=len(raw)-(raw.endswith('。'))
    def scan(a,b,words):
        level=0; found=[]; i=a
        while i<b:
            ch=raw[i]
            if ch in '（(': level+=1
            elif ch in '）)':
                level-=1
                if level<0: raise ValueError('unbalanced')
            if not level:
                for word in words:
                    if raw.startswith(word,i) and i+len(word)<=b:
                        found.append((i,word));i+=len(word)-1;break
            i+=1
        if level: raise ValueError('unbalanced')
        return found
    def expr(a,b,role,depth=0):
        if depth>8: raise ValueError('depth')
        while a<b and raw[a].isspace(): a+=1
        while a<b and raw[b-1].isspace(): b-=1
        if a>=b: raise ValueError('empty')
        cuts=scan(a,b,['并且','或者'])
        if cuts:
            words={w for _,w in cuts}
            if len(words)!=1: raise ValueError('mixed precedence')
            start=a; children=[]
            for i,w in cuts+[(b,'')]:
                children.append(expr(start,i,role,depth+1));start=i+len(w)
            return ('and' if next(iter(words))=='并且' else 'or',*children)
        if raw.startswith('并非（',a) and raw[b-1]=='）':
            if role!='guard': raise ValueError('modal negation not supported')
            return ('not',expr(a+3,b-1,role,depth+1))
        if raw[a]=='（' and raw[b-1]=='）': return expr(a+1,b-1,role,depth+1)
        v=atom_parse(raw[a:b])
        if v is None or v.relation is None: raise ValueError('unsupported atom')
        if role=='guard' and v.modality!='UNSPECIFIED': raise ValueError('modal guard')
        if role=='effect' and v.modality not in ('HARD_CANDIDATE','DIRECTIVE','UNSPECIFIED'): raise ValueError('nonhard effect')
        return ('atom',Atom((a,b),v.metric,v.unit,D(v.threshold),v.relation,v.modality))
    try:
        splits=scan(2,end,['，那么'])
        if len(splits)!=1: return None
        i,w=splits[0];g=expr(2,i,'guard');e=expr(i+len(w),end,'effect')
        if len(atoms(g)+atoms(e))>12: return None
        return Rule(sha256(raw.encode()).hexdigest(),g,e)
    except ValueError: return None

def atoms(tree):
    if tree[0]=='atom': return [tree[1]]
    return [a for child in tree[1:] for a in atoms(child)]

def truth(tree,point):
    k=tree[0]
    if k=='atom':
        a=tree[1];return OPS[a.relation](point[(a.metric,a.unit)],a.threshold)
    if k=='not': return not truth(tree[1],point)
    return (all if k=='and' else any)(truth(c,point) for c in tree[1:])

def evaluate(rule,raw,confirmation,scope,boxes,*,complete,budget=20000):
    # Each box is a qualified joint hypothesis (product *within* box only).
    # Complete support is asserted by trusted host; not inferred here.
    if rule is None or rule!=parse(raw) or confirmation!=(VERSION,rule,scope,'HARD'):
        return 'UNCONFIRMED',0
    if not complete or not boxes: return 'UNKNOWN_SUPPORT',0
    if type(budget) is not int or not 1<=budget<=20000: return 'UNKNOWN_BUDGET',0
    all_atoms=atoms(rule.guard)+atoms(rule.effect)
    keys=sorted({(a.metric,a.unit) for a in all_atoms})
    grids=[]; total=0
    for box in boxes:
        reps=[]
        if set(box)!=set(keys): return 'UNKNOWN_SCOPE',0
        for key in keys:
            lo,hi=box[key]
            if not all(type(v) is D and v.is_finite() and 0<=v<=10**11 and v.as_tuple().exponent>=-8 for v in (lo,hi)) or lo>hi:
                return 'UNKNOWN_SCOPE',0
            cuts=sorted({lo,hi,*[a.threshold for a in all_atoms if (a.metric,a.unit)==key and lo<=a.threshold<=hi]})
            # Exact on each open cell and at every threshold boundary.
            reps.append(cuts+[(a+b)/2 for a,b in zip(cuts,cuts[1:])])
        n=1
        for rs in reps: n*=len(rs)
        total+=n
        if total>budget: return 'UNKNOWN_BUDGET',0
        grids.append(reps)
    active=good=bad=False
    for reps in grids:
        for xs in product(*reps):
            p=dict(zip(keys,xs));g=truth(rule.guard,p);e=truth(rule.effect,p)
            active |= g;good |= (not g or e);bad |= (g and not e)
    return ('INACTIVE' if not active else 'PASS' if not bad else 'FAIL' if not good else 'POSSIBLE'),total
