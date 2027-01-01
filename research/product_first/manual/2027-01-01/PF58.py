"""PF58 2027-01-01 synthetic public development NOT_ADMITTED.
Run with PF50..57 alongside, PYTHONPATH=src python PF58.py at CG13 b1cad245.
Read-only candidate graph. User statements are local assumptions, never rules for others.
"""
import re
from itertools import combinations
from PF52 import routes,reference
from psychohistory.joint_plan import valid

def atom(s):
    if re.search('不|没|别|仅|大概|他|她|也许|可以把|否|并|除|还需|或者|未|可能|朋友',s):raise ValueError
    return valid(s)
def terms(s):
    return {atom(x) for x in re.split('和|、',s)}
def parse(text):
    goals=set();known=set();cards={};cap={};proof=[]
    for part in re.finditer('[^，。；]+',text):
        c=part[0]
        if m:=re.fullmatch('我想拿到(.+)',c):
            goals.update(terms(m[1]));role='goal'
        elif m:=re.fullmatch('我已有(.+)',c):
            known.update(terms(m[1]));role='known'
        elif m:=re.fullmatch('(预算|可用)([0-9]{1,5})(元|分钟)',c):
            if (m[1],m[3]) not in [('预算','元'),('可用','分钟')] or m[3] in cap:raise ValueError
            cap[m[3]]=int(m[2]);role='limit'
        elif m:=re.fullmatch('(?:有了(.+?)才能)?(.+?)花([0-9]{1,5})元用([0-9]{1,5})分钟得到(.+)',c):
            # In an explicitly delimited action label, a final 约 precedes 花, not a number.
            label=m[2]
            if re.fullmatch('[一-鿿]{1,15}约',label):
                atom(label[:-1]);name=label
            else:name=atom(label)
            if name in cards:raise ValueError
            cards[name]=(terms(m[1]) if m[1] else set(),terms(m[5]),int(m[3]),int(m[4]))
            role=name
        else:raise ValueError
        proof.append((role,part.span(),c))
    if not goals or len(cap)!=2 or not 1<=len(cards)<=6:raise ValueError
    return goals,known,[cap['元'],cap['分钟']],cards,proof

def solve(text):
    try:goals,known,limits,cards,proof=parse(text)
    except ValueError:return 'REVIEW',{}
    # Find unresolved external preconditions, never supply the requested end goal.
    outputs=set().union(*(c[1] for c in cards.values()))
    if goals-known-outputs:return 'MISSING_RULE',goals-known-outputs
    unknown=set().union(*(c[0] for c in cards.values()))-outputs-known
    if len(unknown)>5:return 'REVIEW',{}
    possibilities={}
    for n in range(len(unknown)+1):
        for keys in combinations(sorted(unknown),n):
            required=frozenset(keys)
            if any(k<=required for k in possibilities):continue
            state=known|set(required),set(),limits,{}
            plans=routes(cards,goals,state)
            assert set(plans)==reference(cards,goals,state)
            if plans:
                possibilities[required]=[(path,tuple(sum(cards[k][j] for k in path) for j in (2,3))) for path in plans.values()]
    if not possibilities:return 'NO_ROUTE_IN_DESCRIPTION',{}
    return ('TRIAL' if frozenset() in possibilities else 'ASK'),possibilities

base='我想拿到海报和展签，预算80元，可用60分钟，排版花20元用30分钟得到版稿，有了版稿才能印刷花40元用20分钟得到海报，有了版稿才能制签花20元用10分钟得到展签'
lab='我想拿到样片，预算50元，可用90分钟，有了借用证才能录制花10元用60分钟得到素材，有了素材才能剪辑花40元用30分钟得到样片'
trip='我想拿到入场券，预算60元，可用30分钟，网上预约花60元用10分钟得到入场券，现场排队花30元用30分钟得到入场券'
cases=[base,base.replace('60分钟','59分钟'),lab,lab+'，我已有借用证',trip,
       '我想拿到电子稿，预算10元，可用15分钟，有了扫描件才能转换花0元用5分钟得到电子稿，有了电子稿才能导出花0元用5分钟得到扫描件',
       trip.replace('我想拿到入场券','我想拿到通行证'),
       '我只有一小时和80块，海报跟展签能共用一次排版吗？排版半小时20块，印海报20分钟40块，做展签10分钟20块。']
if __name__=='__main__':
    from PF57 import Desk as Prior
    from psychohistory.local_desk import Desk
    from tempfile import TemporaryDirectory
    from pathlib import Path
    with TemporaryDirectory() as tmp:
        d=Desk(Path(tmp)/'demo')
        for s in cases:
            session=d.run(dict(op='open'))
            q=d.run(dict(op='ask',text=s,session=session['session'],revision=session['revision']))['trial']
            print(q['status'],q.get('write'),Prior().ask(s)[0],solve(s))
    assert [solve(s)[0] for s in cases]==['TRIAL','NO_ROUTE_IN_DESCRIPTION','ASK','TRIAL','TRIAL','NO_ROUTE_IN_DESCRIPTION','MISSING_RULE','REVIEW']
    assert solve(base)==('TRIAL',{frozenset():[(['排版','印刷','制签'],(80,60))]})
    assert list(solve(lab)[1])==[{'借用证'}]
    assert len(solve(trip)[1][frozenset()])==2
    for s in [base+'，还有运费',trip.replace('网上预约','不能网上预约'),lab.replace('我想','朋友想'),base+'，预算90元']:
        assert solve(s)[0]=='REVIEW'
    try:valid('网上预约')
    except ValueError:pass
    else:raise AssertionError
    assert solve(trip.replace('花60元','花约60元'))[0]=='REVIEW'
    from itertools import permutations
    for text in (base,base.replace('展签','目录').replace('海报','手册').replace('版稿','母版').replace('排版','设计').replace('印刷','装订').replace('制签','编目')):
        clauses=text.split('，')
        for perm in permutations(clauses[3:]):
            sample='，'.join(list(perm)+clauses[:3])
            result=solve(sample)[1][frozenset()]
            assert len(result)==1 and result[0][1]==(80,60) and len(result[0][0])==3
            assert all(sample[i:j]==span for _,(i,j),span in parse(sample)[4])
    assert list(solve(base.replace('排版花20元用30分钟得到版稿，',''))[1])==[{'版稿'}]
    print('transfer checks passed')

"""
2027-01-01 研究记录，main 5c72340f1，PF57 c695fa7f3，五轨头未变，E初始化。
首次联测中“网上预约”被 CG13 valid 拒绝，两个相关案例转核对。仅在本原型
限定动作名末字且紧随花费结构时处理，未改原生。原始拒绝和约数控制保留。
8条公开自编开发输入，CG13 Desk 8 UNKNOWN 无写入，PF57 8 REVIEW。
PF58 修订后3条可试算，1条追问，2条当前描述无路径，1条缺目标规则，
1条自由改写仍未解析。开发期已看过用例，无独立验证。12个名称与顺序变体
来自同一个关系图，不增加独立样本。复算共享输入结构，只检验求解结果。
接口：句段位置、目标、已有事实、同一期间可用资源、前置、结果、成本。
所有动作仅为用户假设，单位人民币元与分钟，串行、结果可复用、无耗材冲突。
一个动作一次。不推断遗漏费用。缺少内部起点的环只报告当前描述无解。
工程建议：把候选图与原句并列供核对，再送入现有规划器。明确区分来自用户的
规则和真实资料。未验证开放语言、连续修订、权限持久化或真机。
"""
