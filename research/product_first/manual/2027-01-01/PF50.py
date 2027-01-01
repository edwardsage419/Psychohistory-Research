"""PF50 synthetic development, NOT_ADMITTED, 2027-01-01.
Run PYTHONPATH=src python PF50.py from platform/future_model at CG13
b1cad245356b0ef8f345d64af32a8336071e3b0a. No accounts or persistence.
"""
from hashlib import sha256
from itertools import product
from psychohistory.decision_event_projection import Event, project
from psychohistory.plan_rules import derive
from psychohistory.decision_hub import DecisionHub
from psychohistory.contracts import canonical
hub=DecisionHub()
# One owner, one month. Net capacity after existing commitments.
# Envelope simulation only. Trusted receipts are fixture inputs.
def make(key,value,version=1,t=1,known=None,kind='fact',withdrawn=False,session='demo'):
    raw=canonical([key,value])
    return Event(session,key,key,f'{session}:{key}:{version}:{kind}',sha256(raw.encode()).hexdigest(),
                 1,version,t,known or t,kind=kind,withdrawn=withdrawn),value

stream=[make('预算',1400),make('空闲小时',10),make('岗位需培训',True),
        make('培训费',600),make('搬家费',900),make('培训小时',6),make('搬家小时',4),
        make('搬家费',400,2,2,kind='hypothesis'),
        make('预算',5000,2,2,session='other'),
        make('岗位需培训',False,2,2,3),make('搬家费',750,2,4),
        make('空闲小时',8,2,5),make('搬家费',750,3,6,withdrawn=True)]
receipts={e.receipt() for e,v in stream}
def world(rows,t):
    p=project([e for e,v in rows],session='demo',at=t,host_receipts=receipts)
    if p['conflicts'] or p['identity_conflicts']:raise ValueError('conflict')
    data={}
    for e,v in rows:
        if e.receipt() not in receipts or e.received>t:continue
        if p['active'].get(e.source)==e.event_id:
            if e.raw_sha256!=sha256(canonical([e.source,v]).encode()).hexdigest():raise ValueError('payload')
            data[e.source]=v
    return data,p['active']

names=['申请岗位','培训','搬家']
def evaluate(w,t):
    types={a:'task' for a in names}|{'职业机会':'goal'}
    facts=[(('serves',names[0],'职业机会'),True,'scenario')]
    if w.get('岗位需培训') is True:
        facts.append((('depends',names[0],names[1]),True,'requirement'))
    graph=derive(types,facts)
    needs=graph.status(('needs',names[0],names[1]))=='PROVED'
    if '岗位需培训' not in w:raise ValueError('unknown prerequisite')
    assert (graph.status(('supports',names[1],'职业机会'))=='PROVED')==needs
    state=dict(decision_id='0'*32,revision=t,question='本月如何组合申请、培训与搬家？',
               confirmed=True,constraints_confirmed=True,deadline='本月底',
               objectives=[dict(id='g'+str(i),label=a,unit='行动',direction='max') for i,a in enumerate(names)],
               constraints=[],options=[])
    for key,unit,id in [('预算','元','money'),('空闲小时','小时','time')]:
        state['constraints'].append(dict(id=id,label=key,unit=unit,threshold=w[key],operator='<=',source='fixture'))
    skipped=set()
    for a,b,c in product((0,1),repeat=3):
        tag=f'p{a}{b}{c}'
        if a and needs and not b:
            skipped.add(tag);continue
        m={}
        for id,unit,x,y in [('money','元','培训费','搬家费'),('time','小时','培训小时','搬家小时')]:
            parts=[w.get(k) for k,take in [(x,b),(y,c)] if take]
            n=None if None in parts else sum(parts)
            m[id]=dict(unit=unit,lower=n,upper=n,kind='unknown' if n is None else 'synthetic',source='fixture')
        state['options'].append(dict(id=tag,label='+'.join(n for n,on in zip(names,(a,b,c)) if on) or '暂缓',measurements=m))
    result=hub.analyze(state)
    verdict={r['option_id']:r['status'] for r in result['feasibility']}
    verdict.update({k:'PREREQUISITE' for k in skipped})
    return verdict

# Independent expected changes. Application itself assumed free and already prepared.
expected=[
 dict(p100='PREREQUISITE',p101='PREREQUISITE',p011='REJECT',p111='REJECT'),
 {},dict(p100='ACCEPT',p101='ACCEPT'),dict(p011='ACCEPT',p111='ACCEPT'),
 dict(p011='REJECT',p111='REJECT'),dict(p001='UNRESOLVED',p101='UNRESOLVED')]
if __name__=='__main__':
    previous=dict.fromkeys(('p'+format(i,'03b') for i in range(8)),'ACCEPT')
    first=None
    for t,change in enumerate(expected,1):
        w,ids=world(stream,t)
        assert world(list(reversed(stream))+stream,t)==(w,ids)
        status=evaluate(w,t)
        if not first:first=status
        delta={k:v for k,v in status.items() if previous[k]!=v}
        print(t,delta,status)
        assert delta==change and len(status)==8
        previous=status
    assert evaluate(world(stream,1)[0],1)==first
    assert world(stream+[make('预算',9999,3,4)],5)==world(stream,5)
    try:world([(stream[0][0],9999)]+stream[1:],1)
    except ValueError as e:assert str(e)=='payload'
    else:raise AssertionError

def minimal_routes(status,required,verdict):
    # Remove strict supersets only. No utility ranking or assumption of success.
    routes=[frozenset(n for n,x in zip(names,k[1:]) if x=='1')
            for k,v in status.items() if v==verdict]
    candidates=[s for s in routes if s>=required]
    return [s for s in candidates if not any(r<s for r in candidates)]

if __name__=='__main__':
    requested={names[0],names[2]}
    for t in range(1,7):
        w,ids=world(stream,t)
        status=evaluate(w,t)
        choices=minimal_routes(status,requested,'ACCEPT')
        assert choices==([requested] if 3<=t<=5 else [])
        if t==1:
            assert minimal_routes(status,{names[0]},'ACCEPT')==[{names[0],names[1]}]
            # Isolated what-if. Do not commit to history.
            assert minimal_routes(evaluate(w|{'预算':1500},t),requested,'ACCEPT')==[set(names)]
            assert world(stream,t)[0]['预算']==1400
        if t==6:
            assert minimal_routes(status,requested,'UNRESOLVED')==[requested]
            assert evaluate(w|{'搬家费':1400},t)['p101']=='ACCEPT'
            assert evaluate(w|{'搬家费':1401},t)['p101']=='REJECT'
            assert '搬家费' not in world(stream,t)[0]
    print('Goal routes, isolated alternatives and boundary verified')

"""
PF50 统一认知表示与状态变化研究，接续 PF49 1c7e05231。治理 main 5c72340f1。
M afe041740 共享资源，T f0376080f 修订负担，D e21f539f0 通知时点，
N 21100c446 事件绑定，V 582c46b99 公开对照。E 仍为初始化。
输入按人工标注的事实流与指定目标分开。一个主体当月可用1400元和10小时，
均已扣除原承诺。申请材料已备，申请本身不追加成本，培训是申请资格的唯一
待办前置条件，培训可在申请前完成。搬家与培训无时段冲突假设。无录取预测。
原生 project 还原来源，derive 推导前置和目标关系，DecisionHub 验证共享上限。
研究层将有效事件映射为字段和关系，生成动作子集，筛选包含目标的最小集合。
六次快照共48个组合状态，4个由前置条件排除，44个进入原生底线检查。
第二时点假设低价与他人预算不生效。岗位通知第三时点收到后才解除前置。
第四时点报价750元，第五时点空闲8小时，第六时点撤回报价。
原生结果只表示约束状态。报价撤回后，单独申请可行，申请加搬家只需核实
总搬家费是否超过1400元。培训加搬家已超时，无须为判定该组合再问费用。
未接入自然语言、知识检索、真实授权存储、学习和真机。依赖仅检查共同选入。
下一步交接：从白话候选生成有原文依据的主体、期间、事件、关系和用户目标，
与本脚本人工输入逐层比较。严禁把未提到前置条件解释成明确取消。
"""
