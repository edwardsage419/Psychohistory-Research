"""Preimplementation public synthetic cross-week expectations."""
import json
from pathlib import Path
def base(cash=1000,cap0=10,cap1=8,c0=300,c1=100,t0=3,t1=2,plans=(('课程','本周',450,4),('工具','下周',350,5)),pending=200,unit='人民币'):
    return '，'.join([f'本周我有{cash}{unit}可支配现金',f'本周只有{cap0}小时',f'下周只有{cap1}小时',f'本周已经确定有{c0}{unit}必要支出',f'下周已经确定有{c1}{unit}必要支出',f'本周必须保留{t0}小时处理已有任务',f'下周必须保留{t1}小时处理已有任务',*[f'{name}{week}需要{cost}{unit}和{duration}小时' for name,week,cost,duration in plans],'能否同时完成',*([f'还有{pending}{unit}退款下周可能到账'] if pending is not None else [])])+'。'
def ex(status,cash=None,time=None,maximal=None):return {'status':status,'cash_slack':cash,'time_slack':time,'maximal':maximal}
bad=ex('OUTSIDE_FRAGMENT')
b=base()
first=ex('INSUFFICIENT',[250,-200],[180,60],[['工具'],['课程']])
cases=[]
def add(id,texts,expected):cases.append({'id':id,'texts':texts,'expected':expected})
add('joint-two-weeks',[b,'工具下周价格改成150人民币。','课程本周时间改成8小时。'],[first,ex('FEASIBLE',[250,0],[180,60],[['工具','课程']]),ex('INSUFFICIENT',[250,0],[-60,60],[['工具']])])
add('early-short',[base(cash=500,pending=1000)],[ex('INSUFFICIENT',[-250,-700],[180,60],[[]])])
add('time-does-not-carry',[base(cash=1300,cap0=20,cap1=4)],[ex('INSUFFICIENT',[550,100],[780,-180],[['课程']])])
add('one-plan-multi-segment',[base(cash=1400,plans=(('课程','本周',450,4),('课程','下周',100,2),('工具','下周',350,5)))],[ex('INSUFFICIENT',[650,100],[180,-60],[['工具'],['课程']])])
add('no-pending',[base(pending=None)],[first])
add('pending-large',[base(pending=90000)],[first])
add('local-currency',[base(unit='元')],[first])
add('different-order',[b.replace('450人民币和4小时','4小时和450人民币').replace('350人民币和5小时','5小时和350人民币')],[first])
add('zero-commit',[base(cash=800,c0=0,c1=0,t0=0,t1=0)],[ex('FEASIBLE',[350,0],[360,180],[['工具','课程']])])
add('missing-future-commit',[b.replace('下周已经确定有100人民币必要支出，','')],[bad])
add('duplicate-plan-segment',[b.replace('能否同时完成','课程本周需要100人民币和2小时，能否同时完成')],[bad])
add('mixed-month-week',[b.replace('下周只有8小时','下月只有8小时')],[bad])
add('mixed-currency',[b.replace('350人民币','350元')],[bad])
add('other-owner',[b.replace('课程本周需要','朋友的课程本周需要')],[bad])
add('extra-hard-condition',[b+'工具必须周二完成。'],[bad])
add('wrong-revision-period',[b,'工具本周价格改成150人民币。'],[first,bad])
add('wrong-revision-unit',[b,'工具下周时间改成150人民币。'],[first,bad])
add('unconfirmed-refund-event',[b,'退款到账了。'],[first,bad])
add('withdraw',[b,'撤回本次临时分析的授权。'],[first,ex('WITHDRAWN')])
add('no-period-plan',[b.replace('工具下周需要','工具需要')],[bad])
add('overlapping-unknown',[b.replace('课程本周需要','如果有空课程本周需要')],[bad])
add('missing-time-capacity',[b.replace('下周只有8小时，','')],[bad])
p=Path(__file__).with_name('cases.json');p.write_text(json.dumps({'classification':'AUTHOR_PUBLIC_DEVELOPMENT','cases':cases},ensure_ascii=False,indent=2)+'\n')
