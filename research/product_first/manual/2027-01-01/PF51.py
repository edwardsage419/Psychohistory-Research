"""PF51 2027-01-01 public synthetic NOT_ADMITTED. PYTHONPATH=src python PF51.py
CG13 b1cad245356b0ef8f345d64af32a8336071e3b0a. No writes. Single month.
"""
import re
from itertools import combinations
from psychohistory.plan_rules import calculate
# PF51-demo/1 synthetic action catalog. Preconditions, effects, CNY, minutes.
# Fixed costs, sequential actions, no other scheduling limits. No real offers.
catalog={
 '做项目':(set(),{'作品'},0,240),
 '参加培训':(set(),{'资格'},600,360),
 '凭作品认证':({'作品','认可作品'},{'资格'},100,60),
 '递交申请':({'资格'},{'已申请'},0,60),
 '自行搬家':({'有车'},{'已搬家'},300,300),
 '预约搬运并搬家':(set(),{'已搬家'},900,120)}
lex={'申请岗位':'已申请','完成作品':'作品','搬家':'已搬家'}
def read(s):
    goals=set(); limits={}; evidence=[]
    for m in re.finditer('[^，。]+',s):
        c=m[0]
        if g:=re.fullmatch('(?:我)?(?:本月)?想(.+)',c):
            items=g[1].split('和')
            if not set(items)<=lex.keys():return None
            goals.update(lex[i] for i in items)
        elif g:=re.fullmatch('(?:预算|能用|有)([1-9][0-9]{0,5})(元|小时)',c):
            if g[2] in limits:return None
            limits[g[2]]=int(g[1])
        else:return None
        evidence.append((m.span(),c))
    if goals and len(limits)==2:return goals,[limits['元'],60*limits['小时']],evidence

def run(s,confirmed,cards=catalog):
    parsed=read(s)
    if not parsed:return 'REVIEW'
    goals,limits,spans=parsed
    if not set(confirmed)<={'有车','认可作品'} or any(type(x)!=bool for x in confirmed.values()):raise ValueError
    # Backward relevance, then forward executable sequences. Never assume an unknown.
    wanted=set(goals)
    while True:
        more=set().union(*(req for req,out,*_ in cards.values() if out&wanted))-wanted
        if not more:break
        wanted.update(more)
    rows={}
    def visit(facts,path,asks):
        if goals<=facts:
            cost={k:cards[k][2:] for k in path}
            v,proof=calculate(dict(costs=cost,limits=limits),['deficit'])
            rows[frozenset(path)]=(path,asks,v['totals'],v['deficit'],proof)
            return
        for k,(req,out,*_) in cards.items():
            if not (out-facts)&wanted:continue
            need=req-facts
            if not need<={'有车','认可作品'} or any(confirmed.get(x) is False for x in need):continue
            visit(facts|out|need,path+[k],asks|need)
    visit({k for k,v in confirmed.items() if v},[],set())
    return [v for p,v in rows.items() if not any(q<p for q in rows)]
def feasible(rows):return [p for p,a,t,d,_ in rows if not a and not any(d)]
def oracle(s,f):
    # Independent enumeration by subsets, no relevance pruning or method calls.
    goals,(money,time),_=read(s)
    ok=[]
    for n in range(1,len(catalog)+1):
        for subset in combinations(catalog,n):
            if any(sum(catalog[k][j] for k in subset)>cap for j,cap in [(2,money),(3,time)]):continue
            known={k for k,v in f.items() if v}
            for _ in subset:
                for k in subset:
                    if catalog[k][0]<=known:known.update(catalog[k][1])
            if goals<=known and not any(p<set(subset) for p in ok):ok.append(set(subset))
    return ok
if __name__=='__main__':
    from itertools import product
    from psychohistory.local_desk import Desk
    from tempfile import TemporaryDirectory
    from pathlib import Path
    cases=['本月想申请岗位，预算600元，有7小时','想完成作品和申请岗位，有6小时，预算100元',
           '我想搬家，能用300元，有5小时','本月想申请岗位和完成作品和搬家，预算1000元，有8小时']
    with TemporaryDirectory() as tmp:
        desk=Desk(Path(tmp)/'demo')
        for s in cases:
            session=desk.run(dict(op='open'))
            trial=desk.run(dict(op='ask',text=s,session=session['session'],revision=session['revision']))['trial']
            print(s,trial['status'],trial['write'])
            print([r[:4] for r in run(s,{})])
            for x,y in product([None,True,False],repeat=2):
                f={k:v for k,v in zip(['有车','认可作品'],[x,y]) if v is not None}
                assert {frozenset(p) for p in feasible(run(s,f))}=={frozenset(p) for p in oracle(s,f)}
    for s in ['我不想搬家','如果能搬家','朋友想搬家','我想搬家但别用车','我想搬家，另付押金']:
        assert run(s+'，预算300元，有5小时',{})=='REVIEW'
    assert not feasible(run(cases[-1],{}))
    assert feasible(run(cases[-1],{'认可作品':True}))
    assert not feasible(run(cases[-1],{'认可作品':True},{k:v for k,v in catalog.items() if k!='凭作品认证'}))

def next_step(text,confirmed):
    rows=run(text,confirmed)
    if rows=='REVIEW':return 'REVIEW'
    ready=feasible(rows)
    if ready:return 'OPTIONS',ready
    possible=[r for r in rows if r[1] and not any(r[3])]
    if not possible:return 'NO_ROUTE_IN_CATALOG'
    # Ask only about resource-feasible plans. Prefer a common blocker.
    common=set.intersection(*(r[1] for r in possible))
    field=sorted(common or min((r[1] for r in possible),key=lambda x:(len(x),sorted(x))))[0]
    return 'ASK',field,{'认可作品':'这个岗位允许凭作品取得申请资格吗？','有车':'有可以用于搬家的车吗？'}[field]
if __name__=='__main__':
    assert [next_step(s,{})[0] for s in cases]==['OPTIONS','ASK','ASK','ASK']
    for car in [None,False,True]:
        f={} if car is None else {'有车':car}
        assert next_step(cases[-1],f)[1]=='认可作品'
        assert next_step(cases[-1],f|{'认可作品':False})=='NO_ROUTE_IN_CATALOG'
        assert next_step(cases[-1],f|{'认可作品':True})[0]=='OPTIONS'
    print('verified')

"""
PF51 目标到行动研究。治理 main 5c72340f1，承接 PF50 d6217516a。
五轨 M afe041740 T f0376080f D e21f539f0 N 21100c446 V 582c46b99。
旧归档与 E 初始化不作为当前工程验收。四条公开自编输入在 Desk 全部 UNKNOWN，
无写入。研究入口的四种目标组合各配九种补充信息，36组可行最小行动集合与
同一目录上的子集枚举一致。五条范围外表达转人工核对。与真实岗位规定无关。
使用步骤为 read 保留原文位置，run 按必要前提展开，CG13 calculate 选择
joint-sum/1 和 gap/1，next_step 给出可行项或一个影响可行性的追问。
规则只用于本月模拟，未标周期沿用本月场景。效果单调，不允许重复动作。
未处理执行时限、可撤销效果或不确定成功率。仅六个手编行动，无独立科学证据。
confirmed 仅为模拟确认接口，未贯通 PF50 事件与存储。下一步需核验来源范围、
条件失效与跨场景迁移，保留未识别的输入，禁止把未知知识写成现实事实。
"""
