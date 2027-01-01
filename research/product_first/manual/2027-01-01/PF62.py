"""PF62 research integration 2027-01-01 NOT_ADMITTED. PYTHONPATH=src python PF62.py
CG13 b1cad245 with PF50..61. Synthetic, fixed required actions, no persistence.
"""
from itertools import permutations,product
from PF58 import parse
from PF56 import query
from PF57 import Desk

def policy(log,at,known):
    visible=[(t,v) for t,k,v in log if k<=known and t<=at]
    if not visible:return None
    versions={v for t,v in visible if t==max(x for x,_ in visible)}
    return versions.pop() if len(versions)==1 else None

def decide(text,log,at,known,pending=0,receipts=(),intent='feasibility'):
    ref=query(text)
    if ref!='REVIEW':return 'REFERENCE',ref
    try:goals,have,(total,time),cards,_=parse(text)
    except ValueError:return 'REVIEW',None
    # Bounded specialization: unique producer for each necessary missing fact.
    # Multiple producers or unused actions go to the alternative-route planner.
    required=set(); need=goals-have
    while need:
        fact=need.pop()
        choices=[k for k,v in cards.items() if fact in v[1]]
        if len(choices)!=1:return 'ROUTE_REVIEW',fact
        k=choices[0]
        if k not in required:
            required.add(k);need.update(cards[k][0]-have)
    if required!=set(cards):return 'ROUTE_REVIEW',None
    version=policy(log,at,known)
    if version not in ('flex','fixed'):return 'CHECK_POLICY',None
    if intent not in ('feasibility','balance') or type(pending)!=int or not 0<=pending<=total:raise ValueError
    if not receipts:receipts=(0,)*len(cards)
    if len(receipts)!=len(cards) or any(type(x)!=int or x<0 for x in receipts):raise ValueError
    # Pending amount never enters cash. Independent slot credits are what-if only.
    feasible={}
    for order in permutations(cards) if version=='flex' else [tuple(cards)]:
        facts=set(have);balance=0;floor=0;mins=time
        for i,k in enumerate(order):
            req,out,cost,duration=cards[k]
            if not req<=facts:break
            facts.update(out);mins-=duration
            balance+=receipts[i]-cost;floor=min(floor,balance)
        else:
            if goals<=facts and mins>=0:feasible[order]=(-floor,balance)
    if not feasible:return 'NO_SEQUENCE',None
    minimum=min(v[0] for v in feasible.values())
    low,high=total-pending,total
    common=[p for p,(start,_) in feasible.items() if start<=low]
    status='ASK_SCOPE' if intent=='balance' and pending else 'BLOCKED' if minimum>high else 'ASK_SCOPE' if minimum>low else 'FEASIBLE'
    return status,dict(version=version,opening=(low,high),minimum=minimum,common=common,
            scenario=any(receipts),final_range=(low+next(iter(feasible.values()))[1],high+next(iter(feasible.values()))[1]))

# Original fictional example. Times, costs and facts supplied by the speaker.
sample='我想拿到书和讲义，预算260元，可用60分钟，购书花280元用10分钟得到书，报名花20元用10分钟得到凭证，有了凭证才能领材料花30元用20分钟得到讲义'
rules=[(1,1,'flex'),(2,2,'fixed'),(3,4,'flex')]
if __name__=='__main__':
    assert decide(sample.replace('凭证','凭据'),rules,1,1)[0]=='REVIEW'
    print('PF57',Desk().ask(sample)[0])
    credits=(0,40,30)
    for at,known,want in [(1,1,'FEASIBLE'),(2,2,'BLOCKED'),(3,3,'BLOCKED'),(3,4,'FEASIBLE')]:
        status,data=decide(sample,rules,at,known,receipts=credits)
        print(at,known,status,data)
        assert status==want
    assert decide(sample,rules,3,4)[0]=='BLOCKED'
    assert decide(sample,rules+[(3,4,'fixed')],3,4)[0]=='CHECK_POLICY'
    assert decide(sample,[],1,1)[0]=='CHECK_POLICY'
    assert decide('2024年美国全体的工作参与者平均多久？',[],1,1)[0]=='REFERENCE'
    for cost,want in [(200,'FEASIBLE'),(400,'ASK_SCOPE'),(600,'BLOCKED')]:
        q=f'我想拿到书，预算500元，可用10分钟，购书花{cost}元用10分钟得到书'
        assert decide(q,rules,1,1,200)[0]==want
        if cost==200:assert decide(q,rules,1,1,200,intent='balance')[0]=='ASK_SCOPE'
    n=0
    for total,pending,at,with_credit in product([259,260,279,280,329,330,350],[0,10,30],[1,2],[False,True]):
        status,d=decide(sample.replace('260元',str(total)+'元'),rules,at,at,pending,credits if with_credit else ())
        # Independent closed form: ABC needs 280, BAC/BCA 260; without credits all 330.
        threshold=(280 if at==2 else 260) if with_credit else 330
        assert d['minimum']==threshold
        assert status==('BLOCKED' if total<threshold else 'ASK_SCOPE' if total-pending<threshold else 'FEASIBLE')
        n+=1
    print('cross checks',n)

def dispatch(text,log,at,known,pending=0,receipts=(),intent='feasibility'):
    from PF59 import Trial
    outcome=decide(text,log,at,known,pending,receipts,intent)
    if outcome[0]!='ROUTE_REVIEW':return outcome
    if policy(log,at,known)!='flex' or pending or receipts or intent!='feasibility':
        return 'REVIEW_COMBINATION',None
    try:trial=Trial(text)
    except ValueError:return "REVIEW",None
    if len(trial.tests)>5:return 'REVIEW',None
    report=trial.report()
    return 'ALTERNATIVES',report

if __name__=='__main__':
    from PF58 import trip,lab
    assert dispatch(trip,rules,1,1)[1]['status']=='READY'
    assert dispatch(lab,rules,1,1)[1]['status']=='ASK'
    assert dispatch(trip,rules,2,2)[0]=='REVIEW_COMBINATION'
    print('method selection passed')

"""
PF62 系统审计。2027-01-01 main 5c72340f1，CG13 b1cad245，PF61 7207dfff5。
Python 3.12.16，PYTHONPATH=new13。PF49至61逐个执行退出码全0，
49与51加 native，56加 session。脚本回放不代表端到端能力或独立测试。
资产地图与工程缺口
PF49 手工状态到Hub，50事件与规则，51至52候选与重算，53观察误差未进决策主链。
PF54至57受限白话和统计只读，58至59临时目录与跨轮，60至61类比仅研究提示。
PF62组合 M ccf73a967 付款次序，N d2d5db1e8 关键追问，D ece3e27b7 生效恢复。
T f0376080f V 582c46b99 无更新。E初始化。固定顺序需明确授权的动作顺序，
此处假设规则指定原文顺序。未来入账只能作情景，不能作为实际可用款。
84项同一关系图对照，非独立任务。凭据失败原句保留，凭证变体通过。
当前只提取受限目标和成本，规则、待收口径、时点、意图为结构化输入。
优先工程合同：原文证据与资金期间、备选和前置关系、规则版本和获知时间进入同一状态，
查询返回可执行顺序、各步余额、阻断原因、保留未知、必要追问。不得将情景发布为建议。
验收须有未标注白话、不同表达同义对照、无效授权、撤回重放、三入口一致及独立评价。
尚无独立留出或真机结果。无生产变更。
"""
