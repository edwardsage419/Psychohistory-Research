"""PF49 synthetic public model, NOT_ADMITTED. Python 3. Optional native mode
PYTHONPATH=src python PF49.py native at CG13 b1cad245. No user data.
"""
import sys
from itertools import combinations
from copy import deepcopy
# Input is hand annotated. Effects are scenario assumptions, not causal claims.
# Each action: group, resource consumption, goal increments, required actions.
cases=[
("换工作","我想换工作多陪家人，每月收入最多降1000元。新岗位每周能多空两晚，降薪还没定。留任能多空一晚，我该怎么选？",
 {"月降薪元":1000},("每周空闲晚数",),
 {"留任":("岗位",{"月降薪元":0},(1,),()),"转岗":("岗位",{"月降薪元":None},(2,),())},
 ("转岗","月降薪元",800,1200)),
("学习","我每周有6小时，基础课要4小时，配套练习要先修基础课，练习耗时还没定。另一个独立项目要5小时。想兼顾基础和实践，怎么组合？",
 {"每周小时":6},("基础模块","实践模块"),
 {"基础课":("路径",{"每周小时":4},(1,0),()),"配套练习":("附加",{"每周小时":None},(0,1),("基础课",)),"独立项目":("路径",{"每周小时":5},(0,1),())},
 ("配套练习","每周小时",2,3)),
("居住","我想搬家缩短通勤。每月最多多花600元，搬家最多花2000元。甲房每月多500元，每天省40分钟，搬家费还没确定。乙房每月多400元，每天省20分钟，搬家要1500元。怎么选？",
 {"月增支元":600,"一次元":2000},("每日节省分钟",),
 {"甲房":("房",{"月增支元":500,"一次元":None},(40,),()),"乙房":("房",{"月增支元":400,"一次元":1500},(20,),()),"原住":("房",{"月增支元":0,"一次元":0},(0,),())},
 ("甲房","一次元",1800,2100))]
def decide(case):
    _,_,caps,goals,actions,_=case
    ok={}; blocked={}; pending={}
    for n in range(1,len(actions)+1):
        for plan in combinations(actions,n):
            rows=[actions[p] for p in plan]
            if len(set(r[0] for r in rows))<n or any(not set(r[3])<=set(plan) for r in rows):continue
            assert all(set(r[1])==set(caps) and len(r[2])==len(goals) for r in rows)
            missing=[(p,k) for p in plan for k in caps if actions[p][1][k] is None]
            used={k:sum(r[1][k] for r in rows if r[1][k] is not None) for k in caps}
            excess={k:v-caps[k] for k,v in used.items() if v>caps[k]}
            if excess:blocked[plan]=excess
            elif missing:pending[plan]=missing
            else:ok[plan]=tuple(map(sum,zip(*(r[2] for r in rows))))
    # Only explicitly supplied goals count. Hard ceilings carry no implicit utility.
    front={p:v for p,v in ok.items() if not any(w!=v and all(b>=a for a,b in zip(v,w)) for w in ok.values())}
    return front,pending,blocked

def update(case,action,key,value):
    if type(value)!=int or value<0:raise ValueError
    new=deepcopy(case)
    if key not in new[4][action][1]:raise KeyError(key)
    new[4][action][1][key]=value
    return new

def run():
    expected=[({('留任',)},{('转岗',)}),({('基础课',),('独立项目',)},{('基础课','配套练习')}),({('乙房',)},{('甲房',)})]
    for case,(base,better) in zip(cases,expected):
        a,k,estimate,observed=case[-1]
        baseline,pending,_=decide(case)
        assert set(baseline)==base and list(pending.values())==[[(a,k)]]
        forecast=update(case,a,k,estimate)
        snapshot=decide(forecast)
        assert set(snapshot[0])==better
        # Simulated later quote or measured workload. No action taken.
        revised=update(forecast,a,k,observed)
        result,_,blocked=decide(revised)
        assert set(result)==base and set(blocked)==better
        assert decide(forecast)==snapshot and case[4][a][1][k] is None
        print(case[0],baseline,pending,snapshot[0],blocked,result)
def native():
    from psychohistory.local_desk import Desk
    from tempfile import TemporaryDirectory
    from pathlib import Path
    with TemporaryDirectory() as tmp:
        desk=Desk(Path(tmp)/'demo')
        for label,text,*_ in cases:
            s=desk.run(dict(op='open'))
            q=desk.run(dict(op='ask',session=s['session'],revision=s['revision'],text=text))['trial']
            print(label,q['status'],q.get('write'),str(q.get('dimensions'))[:220],str(q.get('question'))[:120])
if __name__=='__main__':
    run()
    if 'native' in sys.argv:native()

def bridge(case,idx,revision):
    from psychohistory.decision_hub import DecisionHub
    label,text,caps,goals,actions,_=case
    state=dict(decision_id=f'{idx:032x}',revision=revision,question=text,
        confirmed=True,constraints_confirmed=True,deadline='合成测试假定无固定期限',
        objectives=[dict(id=f'g{i}',label=g,unit=g,direction='max') for i,g in enumerate(goals)],
        constraints=[dict(id=f'c{i}',label=k,unit=k,threshold=v,operator='<=',source='PF49 synthetic') for i,(k,v) in enumerate(caps.items())],options=[])
    for n in range(1,len(actions)+1):
        for plan in combinations(actions,n):
            rows=[actions[p] for p in plan]
            if len(set(r[0] for r in rows))<n or any(not set(r[3])<=set(plan) for r in rows):continue
            m={}
            for i,k in enumerate(caps):
                values=[r[1][k] for r in rows]
                v=None if None in values else sum(values)
                m[f'c{i}']=dict(unit=k,kind='unknown' if v is None else 'synthetic',lower=v,upper=v,source='PF49 synthetic')
            state['options'].append(dict(id='p'+str(len(state['options'])),label='+'.join(plan),measurements=m))
    return DecisionHub().analyze(state)
if __name__=='__main__' and 'native' in sys.argv:
    for i,c in enumerate(cases,1):
        a,k,x,y=c[-1]
        for j,r in enumerate([c,update(c,a,k,x),update(c,a,k,y)],1):
            q=bridge(r,i,j)
            expected=['UNRESOLVED','ACCEPT','REJECT'][j-1]
            checks={z['label']:z['status'] for z in q['feasibility']}
            assert len(checks)==[2,3,3][i-1]
            assert all(status==(expected if a in name else 'ACCEPT') for name,status in checks.items())
            print(i,j,checks)

"""
PF49 统一决策模型与资产地图，2027-01-01，公开合成开发。仅抽查，未完成全库审计。
治理 main 5c72340f1，候选 CG13 b1cad245356b0ef8f345d64af32a8336071e3b0a。
上游 PF48 7187b664d。E 仍为初始化。五轨对接建议，未修改自动任务。
M afe041740 提供联合修复，T f0376080f 控制修订负担，D e21f539f0 确认通知适用条件，
N 21100c446 绑定事件身份和内容，V 582c46b99 提供公开计分参照。未取独立留出。

统一对象沿用 DecisionState，附属关系在编译前保留，禁止直接把互斥选项合计。
1 输入。local_desk.Desk.run 进入 local_intake.intake。候选语义必须绑定原文片段、
主体、单位、时间范围、事实或假设、确认状态。复查 semantic_compiler 与 decision_evidence。
2 状态。按问题和版本记录当前资源、承诺、目标、约束、可行动作、未知与来源。
现有 decision_state 有 Option、Objective、Constraint、Scenario，缺少的关联先存在研究层。
3 知识。规则和关系需有来源版本、适用范围、反例。无证据时不推断收益或因果。
4 计划。枚举可组合动作，排除互斥与缺少前置项的组合，再将计划交给 DecisionHub。
先按每个选项自身的 feasibility 判断，整体 ANALYZED 不能代替逐项确认。
只有硬约束确认且可行的候选参与比较。多目标保留不可互相支配项，不生成偏好权重。
5 输出。显示当前可行项、阻断依据、可能改变判断的一问。decision_planner 可作追问候选。
6 修订。按版本重算，原始假设不覆盖。local_history 与 decision_records 需验证授权后保存、
实际反馈、撤回和恢复。比较预测与已发生结果，未选方案保持未知。未做学习或持久化。

本次实测 Desk 3/3 UNKNOWN，write False。学习把两条路径合为540分钟。
人工标注后 3 场景各 3 版本，原生可行性 24/24 符合预期。模拟已确认且无固定期限，
未向 Hub 输入效用评分。目标比较由研究脚本计算。仅限非负可加成本、离散选项，
学习只检查所需前置项存在，未排课。每周空闲晚数及课程模块只是代理指标。
下一验收应从未标注原话开始，隔离改写族；逐层记录证据、方案关系、底线、追问、
修订影响和未授权写入。保留失败与拒答。三个演示不能替代三类各20个独立任务。
"""
