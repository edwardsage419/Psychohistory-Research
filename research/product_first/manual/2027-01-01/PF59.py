"""PF59 public synthetic 2027-01-01 NOT_ADMITTED. PYTHONPATH=src python PF59.py
at CG13 b1cad245 with PF50..58 beside this file. Trial memory only.
"""
import re
from copy import deepcopy
from itertools import combinations
from PF58 import parse,base,lab,trip
from PF57 import candidates
from PF55 import Session
from PF52 import snapshot,recover,routes,reference

class Trial(Session):
    def __init__(self,text):
        self.text=text
        goals,known,self.cap,cards,self.spans=parse(text)
        self.scope='trial'
        tag=lambda v:('local',v)
        self.goals=set(map(tag,goals))
        self.initial=set(map(tag,known))
        self.cards={tag(k):(set(map(tag,r)),set(map(tag,o)),y,t) for k,(r,o,y,t) in cards.items()}
        outside=set.union(*(c[0] for c in cards.values()))-set.union(*(c[1] for c in cards.values()))-known
        if len(outside)>5:raise ValueError
        self.tests={tag(x):'有'+x for x in outside}
        self.rows=[];self.receipts=set();self.versions={}
    def report(self):
        facts,used,left,trace=snapshot(self.rows,self.receipts,self.scope,len(self.rows),self.cap)
        unknown=set();have=self.initial|{v for v in facts if isinstance(v,tuple)}
        for k in self.tests:
            pin=repr(k).encode().hex()
            if pin in facts:have.add(k)
            elif self.scope+'/rule/'+pin not in trace:unknown.add(k)
        state=have,used,left,trace
        possible={}
        for n in range(len(unknown)+1):
            for group in combinations(sorted(unknown),n):
                if any(prev<=set(group) for prev in possible):continue
                trial=(have|set(group),used,left,trace)
                plans=routes(self.cards,self.goals,trial)
                assert set(plans)==reference(self.cards,self.goals,trial)
                if plans:
                    possible[frozenset(k[1] for k in group)]={tuple(k[1] for k in p):tuple(sum(self.cards[k][j] for k in p) for j in (2,3)) for p in plans.values()}
        kept=recover(self.cards,self.goals,state)
        status='DONE' if self.goals<=have else 'READY' if frozenset() in possible else 'ASK' if possible else 'PARTIAL' if kept else 'BLOCKED'
        return dict(status=status,left=left,plans=possible,reachable={frozenset(x[1] for x in g) for g in kept},done={x[1] for x in self.goals&have})

class Timeline:
    def __init__(self,text):
        self.states=[Trial(text)];self.inputs=[text]
    def turn(self,text,rev,consent=False):
        if type(rev)!=int or rev!=len(self.states)-1:return 'STALE'
        s=deepcopy(self.states[-1]);before=s.report()
        m=re.fullmatch('(.+?)费用改为([0-9]{1,5})元',text)
        if m:
            key=('local',m[1])
            if key not in s.cards:return 'REVIEW'
            if 'actual/'+repr(key) in s.versions:return 'LOCKED'
            r,o,_,t=s.cards[key]
            s.cards[key]=r,o,int(m[2]),t
        else:
            hits=candidates(text,s)
            if len(hits)!=1:return 'REVIEW'
            kind,data=hits[0]
            if kind=='condition':s.answer(*data,len(s.rows),True)
            elif kind=='actual':
                k,edit,done,y,t=data
                if edit or 'actual/'+repr(k) in s.versions:return 'CHECK_HISTORY'
                out=s.cards[k][1]
                if len(out)!=1:return 'CHECK_EFFECT'
                s.observe(k,y,t,out if done else set(),len(s.rows),True)
            else:return 'REVIEW'
        after=s.report()
        if consent is not True:return 'PREVIEW',after
        self.states.append(s);self.inputs.append(text)
        return after['status'],{k:(before[k],v) for k,v in after.items() if before[k]!=v}

if __name__=='__main__':
    x=Timeline(base); old=x.states[0].report()
    assert old['plans'][frozenset()]=={('排版','印刷','制签'):(80,60)}
    assert x.turn('印刷费用改为50元',0)[0]=='PREVIEW' and len(x.states)==1
    assert x.turn('排版已完成，实际花了20元，用了30分钟',0,True)[0]=='READY'
    assert x.turn('排版费用改为0元',1,True)=='LOCKED'
    assert x.turn('印刷费用改为50元',0,True)=='STALE'
    flag,changes=x.turn('印刷费用改为50元',1,True)
    print(flag,changes)
    assert flag=='PARTIAL' and changes['reachable'][1]=={frozenset(['展签']),frozenset(['海报'])}
    assert x.turn('印刷费用改为40元',2,True)[0]=='READY'
    assert x.turn('印刷已完成，实际花了40元，用了20分钟',3,True)[0]=='READY'
    assert x.turn('制签已完成，实际花了20元，用了10分钟',4,True)[0]=='DONE'
    assert x.states[0].report()==old and x.states[-1].report()['left']==[0,0]
    y=Timeline(lab)
    assert y.states[0].report()['status']=='ASK'
    assert y.turn('确认有借用证',0,True)[0]=='READY'
    assert y.turn('录制没成功，实际花了10元，用了60分钟',1,True)[0]=='BLOCKED'
    assert y.states[-1].report()['left']==[40,30]
    z=Timeline(trip)
    assert z.turn('网上预约费用改为70元',0,True)[0]=='READY'
    assert z.states[-1].report()['plans'][frozenset()]=={('现场排队',):(30,30)}
    assert z.turn('全部费用改为0元',1,True)=='REVIEW'
    print('replay verified')

def diagnosis(s):
    report=s.report()
    if report['status'] not in ('BLOCKED','PARTIAL'):return []
    # Isolate resource limits from logical preconditions on a disposable copy.
    test=deepcopy(s)
    test.cap=[10**9,10**9]
    rows=test.report()['plans'].get(frozenset(),{})
    deficits={}
    for path,cost in rows.items():
        gap=tuple(max(0,c-l) for c,l in zip(cost,report['left']))
        deficits.setdefault(gap,[]).append(path)
    return [(d,paths) for d,paths in deficits.items()
            if not any(e!=d and all(i<=j for i,j in zip(e,d)) for e in deficits)]

def replay(timeline):
    copy=Timeline(timeline.inputs[0])
    for i,text in enumerate(timeline.inputs[1:]):
        copy.turn(text,i,True)
    return [s.report() for s in copy.states]

if __name__=='__main__':
    assert diagnosis(x.states[2])==[((10,0),[('印刷','制签')])]
    assert diagnosis(y.states[-1])==[]
    for line in (x,y,z):
        assert replay(line)==[s.report() for s in line.states]
    print('replayed',sum(len(t.states) for t in (x,y,z)))
    # Two nondominated repairs, do not set a price on waiting.
    w=Timeline(trip.replace('预算60元，可用30分钟','预算40元，可用20分钟'))
    assert {g for g,_ in diagnosis(w.states[0])}=={(20,0),(0,10)}
    print(diagnosis(w.states[0]))

"""
PF59 2027-01-01 main 5c72340f1，承接 PF58 a6ac86c35，五轨与 E 无变化。
研究链路：PF58 语句临时图，PF57 追答候选，PF55 内存事件，PF52 行动搜索，
CG13 事件投影和方法调用。费用修订保存为新视图，不改变既有支出。
输出区分实际完成、可达组合、待确认、资源差额。差额只供假设分析，不能修改底线。
三条作者会话11个状态从原文重放一致。额外冲突例保留20元或10分钟两种补救。
复算仅对受限小图，完整输入按单一期间顺序执行，未知先决条件只查外部节点。
一次行动仅允许一次尝试，结果按显式反馈记录，错报需核对。未处理跨会话存储、
开放口语、真实授权、未观察行动的成功率及真实长期效果。无独立验收。
"""
