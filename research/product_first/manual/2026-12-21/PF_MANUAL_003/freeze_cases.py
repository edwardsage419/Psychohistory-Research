"""Author-created fictional development contract. Freeze before implementation."""
import json
from pathlib import Path
def joint(cash=1000,hours=10,comm=300,book=3,plans=(('课程',450,4),('工具',350,5)),pending=100,unit='元'):
    return '，'.join([f'本周我有{cash}{unit}可支配现金',f'本周只有{hours}小时',f'已经确定有{comm}{unit}必要支出',f'必须保留{book}小时处理已有任务',*[f'{name}需要{cost}{unit}和{duration}小时' for name,cost,duration in plans],'能否同时完成',*([f'还有{pending}{unit}退款没到账'] if pending is not None else [])])+'。'
def exp(status,cash=None,time=None,options=None):
    return {'status':status,'slack':[cash,time] if cash is not None or time is not None else None,'maximal':options}
base=joint()
cash='本月我有800元可支配现金，已经确定有200元必要支出，想买300元的教材和300元的耳机，都能买吗？还有50元退款没到账。'
bad=exp('OUTSIDE_FRAGMENT')
cases=[]
def add(id,texts,expects): cases.append({'id':id,'texts':texts,'expected':expects})
add('both-short-revise',[base,'工具价格改成250元。','工具时间改成3小时。'],[
    exp('INSUFFICIENT',-100,-120,[['工具'],['课程']]),exp('INSUFFICIENT',0,-120,[['工具'],['课程']]),exp('FEASIBLE',0,0,[['工具','课程']])])
add('one-resource-fails',[joint(cash=1250,hours=8)], [exp('INSUFFICIENT',150,-240,[['工具'],['课程']])])
add('all-fit',[joint(cash=1200,hours=13)],[exp('FEASIBLE',100,60,[['工具','课程']])])
add('three-plan-conflict',[joint(cash=1000,hours=10,comm=100,book=1,plans=(('课程',600,2),('工具',200,6),('教材',200,3)),pending=None)],[exp('INSUFFICIENT',-100,-120,[['工具','教材'],['工具','课程'],['教材','课程']])])
# Correct above: time 6+3=9, 2+6=8, 2+3=5, all 11; three pair plans feasible.
add('commitments-already-short',[joint(cash=200,hours=2,comm=300,book=3,pending=None)],[exp('INSUFFICIENT',-900,-600,[])])
add('pending-not-available',[joint(cash=1000,hours=12,pending=9000)],[exp('INSUFFICIENT',-100,0,[['工具'],['课程']])])
add('reverse-demand-quantities',[base.replace('450元和4小时','4小时和450元').replace('350元和5小时','5小时和350元')],[exp('INSUFFICIENT',-100,-120,[['工具'],['课程']])])
parts=base.rstrip('。').split('，')
add('reorder-explicit-blocks',['，'.join(parts[i] for i in [4,6,2,1,0,7,5,3])+'。'],[exp('INSUFFICIENT',-100,-120,[['工具'],['课程']])])
add('explicit-currency',[joint(cash=1100,hours=12,unit='人民币')],[exp('FEASIBLE',0,0,[['工具','课程']])])
add('missing-duration',[base.replace('工具需要350元和5小时','工具需要350元和未知时间')],[exp('INSUFFICIENT',-100,None,[['课程']])])
add('unknown-only',[base.replace('1000元','1200元').replace('工具需要350元和5小时','工具需要350元和未知时间')],[exp('UNKNOWN',100,None,[['课程']])])
add('duplicate-plan',[base.replace('工具需要','课程需要')],[bad])
add('cross-period',[base.replace('本周只有','下周只有')],[bad])
add('mixed-units',[base.replace('350元','350人民币')],[bad])
add('dependent-plan',[base.replace('工具需要','工具在课程完成后需要')],[bad])
add('extra-hard-limit',[base+'课程必须在周三完成。'],[bad])
add('hypothetical',[base.replace('课程需要','假设课程需要')],[bad])
add('ambiguous-revision',[base,'价格改成250元。'],[exp('INSUFFICIENT',-100,-120,[['工具'],['课程']]),bad])
add('revision-wrong-unit',[base,'工具时间改成250元。'],[exp('INSUFFICIENT',-100,-120,[['工具'],['课程']]),bad])
add('pending-receipt-unverified',[base,'退款已经到账。'],[exp('INSUFFICIENT',-100,-120,[['工具'],['课程']]),bad])
add('withdraw',[base,'撤回本次临时分析的授权。'],[exp('INSUFFICIENT',-100,-120,[['工具'],['课程']]),exp('WITHDRAWN')])
add('clarify-cash',[cash,'耳机价格改成400元。','耳机的实际价格是400元，不是预算上限。'],[exp('FEASIBLE',0,None,[['教材','耳机']]),exp('NEEDS_ROLE_CONFIRMATION'),exp('ROLE_CLARIFIED_TRIAL',-100,None,[['教材'],['耳机']])])
add('clarify-mismatch',[cash,'耳机价格改成400元。','教材的实际价格是400元，不是预算上限。'],[exp('FEASIBLE',0,None,[['教材','耳机']]),exp('NEEDS_ROLE_CONFIRMATION'),bad])
add('clarify-cap',[cash,'耳机价格改成400元。','耳机的预算上限是400元。'],[exp('FEASIBLE',0,None,[['教材','耳机']]),exp('NEEDS_ROLE_CONFIRMATION'),bad])
add('clarify-value-mismatch',[cash,'耳机价格改成400元。','耳机的实际价格是450元，不是预算上限。'],[exp('FEASIBLE',0,None,[['教材','耳机']]),exp('NEEDS_ROLE_CONFIRMATION'),bad])
add('clarify-no-prior-conflict',[cash,'耳机的实际价格是400元，不是预算上限。'],[exp('FEASIBLE',0,None,[['教材','耳机']]),bad])
# Explicit per-case expectations are public development only; no hidden evaluation.
p=Path(__file__).with_name('cases.json');p.write_text(json.dumps({'classification':'PUBLIC_AUTHOR_DEVELOPMENT','cases':cases},ensure_ascii=False,indent=2)+'\n')
