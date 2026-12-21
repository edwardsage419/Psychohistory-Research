"""Public authored development episodes; desired behavior fixed before replay.
Not an independent holdout, actual user data, or a performance claim.
"""
import json,hashlib
from pathlib import Path
R='这周我有100人民币和4小时，学习要40人民币和2小时，求职要35人民币和1小时，这些事能不能一起做？'
J='这周我有100人民币和4小时，准备要25人民币和2小时，学习要40人民币和1小时，求职要35人民币和1小时，学习依赖准备，求职依赖准备，这些事能不能一起做？'
F='AGGREGATE_FEASIBLE';I='INSUFFICIENT';N='NEEDS_CLARIFICATION';U='UNKNOWN';D='DESCRIPTIVE_FEEDBACK';C='CONDITIONAL_INVARIANT'
cases=[]
def add(id,scene,turns,wanted,*,numeric=None,why='',question=None,feedback=None):
    assert len(turns)==len(wanted)
    cases.append(dict(id=id,scene=scene,turns=turns,wanted=wanted,numeric=numeric or {},question=question or {},feedback=feedback or {},purpose=why))
add('R01','PF-R',[R],[F],numeric={'0':{'cash':75,'time':180}},why='明确总预算与耗时')
add('R02','PF-R',[R.replace('100人民币','70人民币')],[I],numeric={'0':{'cash':75,'time':180}},why='只需现金不足')
add('R03','PF-R',[R.replace('4小时','2小时')],[I],numeric={'0':{'cash':75,'time':180}},why='只需时间不足')
add('R04','PF-R',[R.replace('人民币','元'),'币种是人民币'],[N,F],question={'0':['currency']},numeric={'1':{'cash':75,'time':180}},why='一次币种核对')
add('R05','PF-R',[R.replace('人民币','元').replace('4小时','1小时')],[I],question={'0':[]},why='币种未知但时间已不足')
add('R06','PF-R',[R.replace('35人民币和1小时','35人民币'),'求职耗时1小时'],[N,F],question={'0':['demand:求职:time']},numeric={'1':{'cash':75,'time':180}},why='只问缺失任务耗时')
add('R07','PF-R',[R.replace('100人民币','60人民币').replace('35人民币和1小时','35人民币')],[I],question={'0':[]},why='时间缺失但资金已不足')
add('R08','PF-R',['这周我有100.50人民币和4小时，学习需要40.25人民币和2小时，求职需要35.25人民币和1小时，这些事能不能一起做？'],[F],numeric={'0':{'cash':7550,'time':180}},why='小数货币尺度')
add('R09','PF-R',['这周我手头只有100人民币，还能挤出4小时，想花40人民币学两小时，再花35人民币找工作一小时，时间和钱够吗？'],[F],why='真实白话式表达，不要求特殊句式')
add('R10','PF-R',['这周我有100人民币和4小时，学习要60人民币和2小时，求职要60人民币和1小时，另有40人民币还没到账，这些事能不能一起做？'],[I],why='未来到账不得参与真实可用资金')
add('R11','PF-R',[R.replace('35人民币','35美元')],[U],why='混币种，不直接合计')
add('R12','PF-R',[R.replace('40人民币','约40人民币')],[N],why='近似值需明确，不能精确放行')
add('P01','PF-P',[J],[F],numeric={'0':{'cash':100,'time':240}},why='共享准备一次计量')
add('P02','PF-P',[J.replace('100人民币','99人民币')],[I],numeric={'0':{'cash':100,'time':240}},why='共同预算少1')
add('P03','PF-P',[J.replace('求职依赖准备','求职依赖准备，准备依赖求职')],[U],why='依赖循环不能排程')
add('P04','PF-P',[J,'更正学习费用45人民币'],[F,I],numeric={'1':{'cash':105,'time':240}},why='明确更正来源')
add('P05','PF-P',[J,'学习费用改成45人民币'],[F,I],numeric={'1':{'cash':105,'time':240}},why='普通修订说法，实际可能未覆盖')
add('P06','PF-P',[R,'更正它费用45人民币'],[F,C],question={'1':[]},why='有限指代候选均可行，仅条件结论')
add('P07','PF-P',[R,'更正它费用63人民币'],[F,N],question={'1':['identity']},why='不同指代改变可行性，需要问对象')
add('P08','PF-P',[R,'更正它费用63人民币','我指的是学习'],[F,N,F],numeric={'2':{'cash':98,'time':180}},why='最少必要指代追问')
add('P09','PF-P',[J,'更正学习费用45人民币','撤回更正'],[F,I,F],numeric={'2':{'cash':100,'time':240}},why='撤回源修订')
add('P10','PF-P',[J,'假设学习费用45人民币'],[F,U],why='假设不能当现实承诺；本桥接保留未知')
add('P11','PF-P',['本周我有100人民币和4小时，学习要40人民币和2小时，能一起做吗；下周我有50人民币和2小时，求职要35人民币和1小时，能一起做吗'],[U],why='多周期不可直接合并')
add('P12','PF-P',['这周我有100人民币和4小时，准备资料要25人民币和2小时，学习要40人民币和1小时，求职要35人民币和1小时，学习和求职都得先准备资料，这些事能不能一起做？'],[F],why='普通共享前驱表达')
add('F01','PF-F',[R,'实际学习费用45人民币'],[F,D],feedback={'1':[['学习',0,40,45]]},why='事实报告不自动写账')
add('F02','PF-F',[R,'实际学习耗时3小时'],[F,D],feedback={'1':[['学习',1,120,180]]},why='时长误差，不推断学习效果')
add('F03','PF-F',[R,'实际学习费用45人民币，实际学习耗时3小时'],[F,D],feedback={'1':[['学习',0,40,45],['学习',1,120,180]]},why='费用和时间分别核对')
add('F04','PF-F',[R,'更正学习费用45人民币','实际学习费用47人民币'],[F,F,D],feedback={'2':[['学习',0,45,47]]},why='区分修订后的试算与实际')
add('F05','PF-F',['实际学习花了40人民币和2小时，能总结一下吗？'],[U],why='没有事前预测不能生成预测误差')
add('F06','PF-F',[R,'学习最后花了45人民币，实际用了3小时'],[F,D],why='普通实际反馈表述')
add('F07','PF-F',[R,'学习预计会耗时3小时'],[F,U],why='预计不是已观察实际')
add('F08','PF-F',[R,'实际它费用45人民币'],[F,U],why='实际对象未知，不默认选一项')
add('F09','PF-F',[R,'实际学习费用45美元'],[F,U],why='不能跨币种直接计算实际差额')
add('F10','PF-F',[R,'实际学习费用45人民币','实际学习费用47人民币'],[F,D,D],feedback={'2':[['学习',0,40,45],['学习',0,40,47]]},why='两次报告保留描述，不能自动合并为一次实际付款')
add('F11','PF-F',[R,'撤回试算'],[F,'WITHDRAWN'],why='撤回后不再计算或提议')
add('F12','PF-F',['我上周计划学习2小时，实际学习3小时，但没记录效果，帮我复盘一下'],[D],why='回顾性自报只能描述差额，不能冒充事前冻结预测')
p=Path(__file__).with_name('public_cases.json')
if p.exists():raise SystemExit('frozen fixture file already exists')
raw=(json.dumps({'classification':'PUBLIC_AUTHORED_DEVELOPMENT_BEHAVIOR_CONTRACT','date':'2026-12-21','cases':cases},ensure_ascii=False,indent=2)+'\n').encode()
p.write_bytes(raw);print(len(cases),sum(len(c['turns']) for c in cases),hashlib.sha256(raw).hexdigest())
