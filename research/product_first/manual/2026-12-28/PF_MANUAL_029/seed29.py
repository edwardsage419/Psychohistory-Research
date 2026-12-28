"""Absolute date and count span candidates. No automatic goal/task or preference inference."""
import re,calendar
from datetime import date,timedelta
from copy import deepcopy
from goal25 import SCOPE,day,validate,compare,ACTION as GOAL_ACTION,DIMS
from product23 import need,hashval,norm
from workspace24 import exact,draft,val
from decision_history import integer,label
ACTION='确认目标日期、数量和行动方案仅供条件性规划'
DATE=re.compile(r'(?<!\d)(\d{4})[-/年](\d{1,2})[-/月](\d{1,2})(?:日)?(?!\d)')
# One small candidate vocabulary, not a complete semantic grammar. Scope/action confirmed by the user.
# Chinese is word-class in regex; allow adjacent Chinese. Reject adjacent digit/decimal only.
COUNT=re.compile(r'(?<![0-9.])([0-9]{1,7})\s*(道|题|本|份|次|页|章|个|项|篇)(?![A-Za-z0-9])')

def propose(turns,as_of,offset):
    integer(offset,-840,840);day(as_of);src=draft(turns)['source_hash'];dates=[];counts=[]
    for i,text in enumerate(turns):
        for m in DATE.finditer(text):
            try:z=date(*map(int,m.groups()))
            except ValueError:continue
            dates.append(dict(id='d'+str(len(dates)+1),turn=i,span=list(m.span()),literal=m[0],value=z.isoformat()))
        for m in COUNT.finditer(text):
            if m[2]=='个' and text[m.end():].startswith(('月','星期','小时','钟头','工作日')):continue
            counts.append(dict(id='q'+str(len(counts)+1),turn=i,span=list(m.span()),literal=m[0],value=int(m[1]),unit=m[2]))
    need(len(dates)<=16 and len(counts)<=32,'bounded_seed_candidates')
    packet=norm(dict(source_hash=src,as_of=as_of,timezone_offset_minutes=offset,dates=dates,counts=counts,
                      qualification='LITERAL_CANDIDATES_ONLY_NO_SEMANTIC_ROLE_ASSIGNED'))
    q='请确认哪个日期和数量对应你的目标。' if dates and counts else '请明确希望在什么日期前达到什么可记录的数量。'
    return dict(status='GOAL_SEED_ONLY',packet=packet,packet_hash=hashval(packet),question=q,record_write=False)

def buckets(a,z):
    out=[];cursor=a
    while cursor<z:
        nxt=date(cursor.year+(cursor.month==12),1 if cursor.month==12 else cursor.month+1,1)
        end=min(nxt,z);i=len(out)
        out.append(dict(id='p'+str(i+1),start=cursor.isoformat(),end=end.isoformat(),kind='CURRENT_REPORTED' if i==0 else 'FUTURE_ASSUMPTION',
                        capacity={d:None for d in DIMS},mandatory={d:None for d in DIMS}));cursor=end
    need(1<=len(out)<=8,'bounded_seed_periods');return out

def select(packet,choice,action):
    need(action==ACTION,'explicit_goal_seed_confirmation_required')
    exact(choice,'date_id count_id deadline_mode goal_label metric')
    ds={x['id']:x for x in packet['dates']};qs={x['id']:x for x in packet['counts']};d=ds[choice['date_id']];q=qs[choice['count_id']]
    need(choice['deadline_mode'] in ('INCLUSIVE_DAY','EXCLUSIVE_DAY'),'explicit_deadline_day_inclusion')
    label(choice['goal_label']);label(choice['metric'])
    a=day(packet['as_of']);z=day(d['value'])+timedelta(days=int(choice['deadline_mode']=='INCLUSIVE_DAY'))
    need(0<(z-a).days<=366,'future_bounded_deadline_required')
    ps=buckets(a,z)
    goal=dict(id='goal1',label=choice['goal_label'],metric=choice['metric'],unit=q['unit'],target=q['value'],deadline=ps[-1]['id'])
    b=norm(dict(source_hash=packet['source_hash'],seed_packet_hash=hashval(packet),as_of=packet['as_of'],timezone_offset_minutes=packet['timezone_offset_minutes'],
                goal=goal,periods=ps,selected_date=d,selected_count=q,deadline_mode=choice['deadline_mode']))
    return dict(status='GOAL_SEED_CONFIRMED_DRAFT_ONLY',packet=b,packet_hash=hashval(b),question='你想比较哪些行动方案？',record_write=False)

def compile_scenario(packet,currency,period_amounts,tasks,paths,action):
    need(action==ACTION,'explicit_goal_scenario_scope_required')
    ps=deepcopy(packet['periods']);by={p['id']:p for p in ps};need(isinstance(period_amounts,list) and len(period_amounts)<=len(ps),'bounded_period_declarations')
    used=set()
    for row in period_amounts:
        exact(row,'id capacity mandatory');k=row['id'];need(k in by and k not in used,'unique_period_declaration');used.add(k)
        for kind in ('capacity','mandatory'):
            exact(row[kind],'cash_minor minutes')
            by[k][kind]={d:val(row[kind][d]) for d in DIMS}
    need(isinstance(paths,list) and 1<=len(paths)<=12,'bounded_user_paths')
    pp=[]
    for p in paths:
        exact(p,'id tasks expected_value');pp.append(dict(p,goal=packet['goal']['id']))
    s=norm(dict(scope=SCOPE,as_of=packet['as_of'],timezone_offset_minutes=packet['timezone_offset_minutes'],currency=currency,periods=ps,
                goals=[packet['goal']],tasks=tasks,paths=pp))
    validate(s);return s
