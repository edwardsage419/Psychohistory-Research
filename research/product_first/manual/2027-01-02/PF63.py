"""PF63 2027-01-02 NOT_ADMITTED. Synthetic trials only.
Run beside PF50..62 with PYTHONPATH=src python PF63.py at CG13 b1cad245.
One sequential period, integer yuan/minutes. No future credits, no storage.
"""
from PF59 import Timeline,snapshot
from PF62 import policy,dispatch
from itertools import combinations,product,permutations

def options(state,mode,extra=frozenset()):
    facts,used,left,trace=snapshot(state.rows,state.receipts,state.scope,len(state.rows),state.cap)
    have=state.initial|{f for f in facts if isinstance(f,tuple)}
    unknown=set()
    for k in state.tests:
        pin=repr(k).encode().hex()
        if pin in facts:have.add(k)
        elif 'trial/rule/'+pin not in trace:unknown.add(k)
    if not extra<=unknown:raise ValueError('invalid assumption')
    cards=[k for k in state.cards if k not in used]
    candidates={}
    def visit(start,available,path,cash,time):
        if state.goals<=available:
            candidates.setdefault(frozenset(path),(tuple(k[1] for k in path),cash,time))
            return
        for i,k in enumerate(cards):
            if k in path or mode=='fixed' and i<start:continue
            pre,out,y,t=state.cards[k]
            if pre<=available and out-available:
                visit(i+1,available|out,path+[k],cash+y,time+t)
    visit(0,have|extra,[],0,0)
    return left,unknown,[row for keys,row in candidates.items() if not any(s<keys for s in candidates)]

def frontier(rows):
    # Resource use only. Preserve ties and tradeoffs.
    return sorted(r for r in rows if not any(y<=r[1] and t<=r[2] and (y,t)!=r[1:] for _,y,t in rows))

def decide(s,log,at,known,pending=0):
    mode=policy(log,at,known)
    if mode not in ('fixed','flex'):return 'CHECK_POLICY',{}
    if type(pending)!=int or not 0<=pending<=s.cap[0]:raise ValueError('pending')
    (cash,mins),unknown,rows=options(s,mode)
    low=cash-pending
    def fits(rows,cap):return frontier([r for r in rows if r[1]<=cap and r[2]<=mins])
    robust=fits(rows,low); possible=fits(rows,cash)
    result=dict(balance=(low,cash),minutes=mins,common=robust,upper_only=[r for r in possible if r[1]>low])
    if robust:return ('DONE' if not robust[0][0] else 'READY'),result
    if possible:return 'ASK_SCOPE',result
    for n in range(1,len(unknown)+1):
        groups=[]
        for g in combinations(sorted(unknown),n):
            plans=options(s,mode,set(g))[2]
            if fits(plans,cash):groups.append(([k[1] for k in g],bool(fits(plans,low))))
        if groups:return 'ASK_CONDITION',dict(result,checks=groups)
    return 'NO_FULL_PLAN',result

def oracle(s,mode,cap,mins):
    # Static fixtures only, exhaustive prefix simulation with order restriction.
    names=list(s.cards);valid=[]
    for n in range(1,len(names)+1):
        for p in permutations(names,n):
            if mode=='fixed' and sorted(p,key=names.index)!=list(p):continue
            have=s.initial.copy();left=cap;time=mins
            for k in p:
                pre,out,y,t=s.cards[k]
                if not pre<=have:break
                left-=y;time-=t;have.update(out)
            else:
                if s.goals<=have and min(left,time)>=0:valid.append((cap-left,mins-time))
    return {v for v in valid if not any(w!=v and w[0]<=v[0] and w[1]<=v[1] for w in valid)}

example='我想拿到海报和展签，预算100元，可用80分钟，排版花20元用30分钟得到版稿，有了版稿才能印刷花40元用20分钟得到海报，有了版稿才能制签花20元用10分钟得到展签，快印花95元用25分钟得到海报和展签'
log=[(1,1,'flex')]
if __name__=='__main__':
    x=Timeline(example)
    def check(p,status):
        r=decide(x.states[-1],log,1,1,p)
        print(status,r);assert r[0]==status
    assert dispatch(example,log,1,1,15)[0]=='REVIEW_COMBINATION'
    check(0,'READY');check(15,'READY');check(25,'ASK_SCOPE')
    assert x.turn('排版已完成，实际花了20元，用了30分钟',0,True)[0]=='READY'
    check(15,'READY')
    x.turn('印刷费用改为50元',1,True)
    check(15,'ASK_SCOPE')
    assert decide(x.states[1],log,1,1,15)[0]=='READY'
    assert x.turn('排版费用改为0元',2,True)=='LOCKED'
    assert x.turn('印刷费用改为40元',1,True)=='STALE'
    assert x.turn('印刷费用改为40元',2)[0]=='PREVIEW'
    check(15,'ASK_SCOPE')
    x.turn('印刷费用改为40元',2,True)
    check(15,'READY')
    from PF58 import lab
    y=Timeline(lab)
    assert decide(y.states[0],log,1,1)[0]=='ASK_CONDITION'
    y.turn('确认有借用证',0,True)
    assert decide(y.states[1],log,1,1)[0]=='READY'
    y.turn('录制没成功，实际花了10元，用了60分钟',1,True)
    assert decide(y.states[2],log,1,1)[0]=='NO_FULL_PLAN'
    # Multi-effect actions require explicit evidence per output.
    z=Timeline(example)
    assert z.turn('快印已完成，实际花了95元，用了25分钟',0,True)=='CHECK_EFFECT'
    assert len(z.states)==1
    from copy import deepcopy
    for delivered,expected in [(['海报'],'NO_FULL_PLAN'),(['海报','展签'],'DONE')]:
        branch=deepcopy(z.states[0])
        branch.observe(('local','快印'),95,25,{('local',v) for v in delivered},0,True)
        assert decide(branch,log,1,1)[0]==expected
    # Restore flex only when known. Fixed means original clause order for future work.
    segments=example.split('，')
    reversed_text='，'.join(segments[:3]+segments[4:6]+segments[3:4]+segments[6:])
    policies=[(1,1,'flex'),(2,2,'fixed'),(3,4,'flex')]
    s=Timeline(reversed_text).states[0]
    assert [decide(s,policies,t,k,15)[0] for t,k in [(1,1),(2,2),(3,3),(3,4)]]==['READY','ASK_SCOPE','ASK_SCOPE','READY']
    n=0
    for text,mode,cash,mins,p in product([example,reversed_text],['fixed','flex'],[79,80,95,100],[24,25,59,60],[0,15,25]):
        s=Timeline(text.replace('100元',str(cash)+'元').replace('80分钟',str(mins)+'分钟')).states[0]
        status,data=decide(s,[(1,1,mode)],1,1,p)
        low=oracle(s,mode,cash-p,mins); high=oracle(s,mode,cash,mins)
        assert {row[1:] for row in data['common']}==low
        assert {row[1:] for row in data['upper_only']}==high-low
        assert status==('READY' if low else 'ASK_SCOPE' if high else 'NO_FULL_PLAN')
        n+=1
    print('oracle checks',n)

def delivery(line,text,rev,consent=False):
    import re
    from copy import deepcopy
    if type(rev)!=int or rev!=len(line.states)-1:return 'STALE'
    m=re.fullmatch('(.+?)实际花了([0-9]{1,5})元，用了([0-9]{1,5})分钟，确认仅收到(.+)',text)
    if not m:return 'REVIEW'
    key=('local',m[1]);draft=deepcopy(line.states[-1])
    if key not in draft.cards:return 'REVIEW'
    if 'actual/'+repr(key) in draft.versions:return 'CHECK_HISTORY'
    parts=m[4].split('和')
    effects={('local',n) for n in parts}
    if len(parts)!=len(effects) or not effects<=draft.cards[key][1]:return 'REVIEW'
    draft.observe(key,int(m[2]),int(m[3]),effects,len(draft.rows),True)
    if consent is not True:return 'PREVIEW'
    line.states.append(draft);line.inputs.append(text)
    return 'RECORDED'

if __name__=='__main__':
    receipt='快印实际花了95元，用了25分钟，确认仅收到海报'
    assert delivery(z,receipt,0)=='PREVIEW' and len(z.states)==1
    assert delivery(z,receipt+'和发票',0,True)=='REVIEW'
    assert delivery(z,receipt,0,True)=='RECORDED'
    assert delivery(z,receipt,1,True)=='CHECK_HISTORY'
    final=z.states[-1]
    assert final.report()['done']=={'海报'} and final.report()['left']==[5,55]
    assert decide(final,log,1,1)[0]=='NO_FULL_PLAN'
    retry=Timeline(z.inputs[0])
    assert delivery(retry,z.inputs[1],0,True)=='RECORDED'
    assert retry.states[-1].report()==final.report()
    print('partial delivery replay verified')

"""
研究记录 2027-01-02。main 5c72340f1，PF62 7008aa48f，CG13 #81 候选。
E def4e9bbd，M 4018c39dd，T d909b8b77，D 5ec3f5721，V 1dfa8d18d。
复跑需将前一日PF50至PF62置于同一导入路径。约束源自PF58，修订用PF59，
规则可见性用PF62。合成资金口径为余额包含待收或余额另有待收，待收本身
永不计入。common仅按钱和时间两个维度保留非支配路径，不推断价值排序。
192组同族变体与独立全排列复算一致；复算共用解析及输入，不验证开放语言。
时间上限、规则、待收口径为明确输入；不处理并行、未来入账、跨月或重试。
实际交付必须逐项确认。部分记录用delivery重放，未统一所有事件的回放入口。
条件追问仅支持小规模正前置关系，未证最少提问。模拟授权，未接产品或持久化。
"""
