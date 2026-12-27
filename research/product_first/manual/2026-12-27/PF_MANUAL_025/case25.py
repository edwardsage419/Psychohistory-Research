"""Author-written public synthetic multi-period goal scenarios with expected comparison rows."""
from copy import deepcopy
from goal25 import SCOPE,ACTION
def per(id,a,z,c,t,mc,mt,kind):
    return dict(id=id,start=a,end=z,kind=kind,capacity=dict(cash_minor=c,minutes=t),mandatory=dict(cash_minor=mc,minutes=mt))
def task(id,title,c,t,a,z,preds=()):
    return dict(id=id,label=title,cash_minor=c,minutes=t,earliest=a,latest=z,predecessors=list(preds))
def base(multi=True):
    s=dict(scope=SCOPE,as_of='2027-01-01',timezone_offset_minutes=480,currency='CNY',
      periods=[per('m1','2027-01-01','2027-02-01',100000,240,20000,60,'CURRENT_REPORTED'),per('m2','2027-02-01','2027-03-01',70000,300,10000,60,'FUTURE_ASSUMPTION')],
      goals=[dict(id='learn',label='学习编程',metric='完成练习',unit='题',target=10,deadline='m2')],
      tasks=[task('prep','准备课程',20000,60,'m1','m1'),task('course','学习课程',50000,180,'m2','m2',['prep']),
             task('read','自学资料',30000,120,'m1','m1'),task('project','实践练习',20000,120,'m2','m2',['read'])],
      paths=[dict(id='guided',goal='learn',tasks=['prep','course'],expected_value=10),dict(id='self',goal='learn',tasks=['read','project'],expected_value=8)])
    if multi:
        s['goals'].append(dict(id='career',label='职业准备',metric='完成作品',unit='份',target=1,deadline='m2'))
        s['tasks'].append(task('interview','形成作品',10000,120,'m2','m2',['read']))
        s['paths'].append(dict(id='portfolio',goal='career',tasks=['read','interview'],expected_value=1))
    return s
F='FEASIBLE_UNDER_DECLARED_PERIOD_CAPS';I='INFEASIBLE';U='UNKNOWN'
def cases():
    out=[]
    def emit(id,s,want):out.append(dict(id=id,scenario=s,expected=want))
    emit('G01_multi_shared_tasks',base(),{'guided+portfolio':I,'portfolio+self':F})
    emit('G02_single_goal_options',base(False),{'guided':F,'self':F})
    s=base(False);s['periods'][1]['capacity']['cash_minor']=None;emit('G03_future_unknown',s,{'guided':U,'self':U})
    s=base(False);s['periods'][1]['capacity']['cash_minor']=30000;emit('G04_no_rolling_unused_cash',s,{'guided':I,'self':F})
    s=base(False);s['periods'][0]['capacity']['minutes']=30;emit('G05_existing_mandatory_shortfall',s,{'guided':I,'self':I})
    s=base(False);s['goals'][0]['deadline']='m1';emit('G06_goal_deadline',s,{'guided':I,'self':I})
    s=base(False);s['tasks'][0]['predecessors']=['course'];emit('G07_cycle',s,{'guided':I,'self':F})
    s=base(False);s['tasks'][1]['cash_minor']=None;emit('G08_unknown_cost',s,{'guided':U,'self':F})
    s=base(False);s['periods'][1]['capacity']['cash_minor']=None;s['periods'][0]['capacity']['minutes']=100;emit('G09_known_gap_survives_unknown',s,{'guided':I,'self':I})
    s=base(False);s['paths'].append(dict(id='wait',goal='learn',tasks=[],expected_value=None));emit('G10_explicit_wait',s,{'guided':F,'self':F,'wait':F})
    s=base(False);s['paths'][0]['tasks']=['course'];emit('G11_missing_predecessor',s,{'guided':I,'self':F})
    s=base(False);s['tasks'][1]['earliest']='m1';s['tasks'][1]['latest']='m1';s['periods'][0]['capacity']={'cash_minor':120000,'minutes':360};emit('G12_same_bucket_order_only',s,{'guided':F,'self':F})
    return out
if __name__=='__main__':
    import json
    print(json.dumps(cases(),ensure_ascii=False,indent=2))
