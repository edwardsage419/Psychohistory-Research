"""PF53 2027-01-01. Synthetic public development NOT_ADMITTED.
Run beside PF50..52 with PYTHONPATH=src python PF53.py at CG13 b1cad245.
No model training. All frequencies descriptive. No real persons or persistence.
"""
from dataclasses import dataclass,replace
from fractions import Fraction as F
from PF52 import event,snapshot,routes
from PF51 import read,catalog

@dataclass(frozen=True)
class Observation:
    case:int
    scope:str
    context:str
    action:str
    outcome:int
    received:int
    source:str='observed'
    consent:bool=True

def history(rows,scope,at):
    live={}
    for r in rows:
        if r.scope!=scope or r.received>=at or r.source!='observed' or r.consent is not True:continue
        if type(r.outcome)!=int or r.outcome not in (0,1):raise ValueError('outcome')
        if live.setdefault(r.case,r)!=r:raise ValueError('conflict')
    return list(live.values())

def summary(rows,a,x=None):
    values=[r.outcome for r in rows if r.action==a and (x is None or x==r.context)]
    return (sum(values),len(values))
def freq(pair):
    n,d=pair
    return F(n,d) if d else None

# Two contexts and two routes. Deliberately skewed action selection.
def batch(scope,start,flip=False):
    rows=[]
    for a,x,n,k in [('A','easy',10,9),('A','hard',40,12),('B','easy',40,32),('B','hard',10,2)]:
        for i in range(n):
            y=int((i*k)%n<k)
            rows.append(Observation(start+len(rows),scope,x,a,y^flip,start+len(rows)+1))
    return rows

def bounds(rows):
    # Finite cohort difference Y(A)-Y(B), consistency only. Missing arm in [0,1].
    sa,na=summary(rows,'A'); sb,nb=summary(rows,'B')
    return F(sa-sb-na,len(rows)),F(sa-sb+nb,len(rows))

def score(past,future):
    # Freeze all predictions before inspecting evaluation outcomes.
    frozen=[(F(1,2),freq(summary(past,r.action)),freq(summary(past,r.action,r.context))) for r in future]
    return [sum((p-r.outcome)**2 for p,r in zip(col,future))/len(future) for col in zip(*frozen)]

def probe(text,scope,known,observations,context):
    goals,cap,_=read(text)
    facts=snapshot(known,{e.receipt() for e,v in known},scope,101,cap)
    plans=routes(catalog,goals,facts)
    past=history(observations,scope,101)
    # Route labels mean observed qualification via portfolio or via training.
    # Do not interpret as application success or overall plan probability.
    tags={'凭作品认证':'A','参加培训':'B'}
    return {tuple(path):[(action,summary(past,tags[action],context)) for action in path if action in tags]
            for path in plans.values()}

if __name__=='__main__':
    rows=batch('job',0)
    past=history(rows,'job',101)
    assert len(past)==100
    for x in (None,'easy','hard'):
        print(x,[summary(past,a,x) for a in 'AB'])
    print('bounds',bounds(past))
    for arm in (0,1):
        # Opposite effects compatible with exactly the same observed outcomes.
        pairs=[(r.outcome,1-arm) if r.action=='A' else (arm,r.outcome) for r in past]
        assert F(sum(a-b for a,b in pairs),100)==bounds(past)[arm]
    for flip in (False,True):
        future=batch('job',101,flip)
        assert history(rows+future,'job',101)==past
        scores=score(past,future)
        print(flip,[float(s) for s in scores])
    q='本月想申请岗位，预算600元，有7小时'
    evidence=[event('job','rule/认可作品',True)]
    tagged=probe(q,'job',evidence,rows,'hard')
    print(tagged)
    assert len(tagged)==2
    assert len(probe(q,'job',[],rows,'hard'))==1
    assert all(n==0 for tags in probe(q,'job',evidence,rows,'unseen').values() for _,(_,n) in tags)
    extra=[replace(rows[0],source='forecast'),replace(rows[1],consent=False),
           replace(rows[2],scope='backup'),replace(rows[3],received=101)]
    assert history(rows[4:]+extra,'job',101)==rows[4:]
    assert history(rows+rows,'job',101)==past
    try:history(rows+[replace(rows[0],outcome=0)],'job',101)
    except ValueError:pass
    else:raise AssertionError

def monitor(rows,at,scope):
    # Only complete synthetic blocks. Compare a frozen earlier block against
    # later observed outcomes before displaying its context frequencies.
    early=history(rows,scope,101)
    recent=[r for r in history(rows,scope,at) if 101<=r.case<201]
    if at<202 or len(early)!=100 or len(recent)!=100:return 'UNVERIFIED'
    if any(not summary(early,r.action,r.context)[1] for r in recent):return 'UNVERIFIED'
    baseline,pool,context=score(early,recent)
    return 'HISTORICAL_ONLY' if context<min(baseline,pool) else 'SUSPEND'

def display(records,at):
    status=monitor(records,at,'job')
    options=probe(q,'job',evidence,records,'hard')
    return status,{p:tags if status=='HISTORICAL_ONLY' else None for p,tags in options.items()}

if __name__=='__main__':
    for flip in (False,True):
        records=rows+batch('job',101,flip)
        assert display(records,201)[0]=='UNVERIFIED'
        flag,shown=display(records,202)
        assert set(shown)==set(tagged)
        assert flag==('SUSPEND' if flip else 'HISTORICAL_ONLY')
        assert all((v is None)==flip for v in shown.values())
        assert display(records[:-1],202)[0]=='UNVERIFIED'
        print(flag)

"""
PF53 研究记录。main 5c72340f1，PF52 b77ce575e。E 初始化，五轨未变。
目的：将基于事实的可行性、历史观察、预测误差和因果判断分离。
手工合成100条记录，A 作品认证，B 培训。只观察实际选中路线的资格结果。
总体 A 21/50 B 34/50；简单 9/10 对 32/40；困难 12/40 对 2/10。
同一批观测允许两种相反的潜在结果，样本平均差界为负63至正37个百分点。
不将分层差解释为干预效果。未选结果仅用于数学反例，不进入历史。
冻结后两个各100条的脚本情景，稳定情景有意重复原分布与顺序，反转情景翻转结果。
Brier均方误差，常量0.5、按路线、路线加难度分别为
稳定 0.25 0.2306 0.173；反转 0.25 0.3082 0.481。
monitor 在完整批次到达后才决定是否展示首批历史频数，不能提前检测突变。
保持原计划时点可行集合，未推断新的资格或建议。仅适用于固定编号、模拟授权、
无撤回的两批数据，未验证真实长期效果。未训练模型。无独立留出。
"""
