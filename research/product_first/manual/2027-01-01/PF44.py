"""PF44 2027-01-01 public synthetic development NOT_ADMITTED.
Run alongside PF43 1448fa27. Single dimension per problem. No storage.
M afe04174 timing, N 21100c44 identity, D e21f539f notice, adapted mechanisms.
"""
import re
from itertools import permutations,product
from PF43 import trial
def number(x):
    return int(x) if x.isdigit() else dict(zip('一两二三四五六七八九',[1,2,2,3,4,5,6,7,8,9]))[x]
N='([一两二三四五六七八九]|[1-9][0-9]{0,4})'
U='([次份节本张])'
R=N+'(块|元|分钟|个小时|小时)'
def amount(x,u):
    return ('cash',number(x)*100) if u in ('元','块') else ('time',number(x)*(1 if u=='分钟' else 60))
def extract(text):
    cap=None; tasks=[]; prices=[]; named=set()
    for c in text.split('，'):
        if m:=re.fullmatch('(?:周末有|我手头有|只有|可用|有空)'+R,c):
            if cap:return
            cap=amount(*m.groups());continue
        if m:=re.fullmatch('每'+U+'([一-龥]{0,6})'+R,c):
            prices.append((m[1],m[2],amount(m[3],m[4])));continue
        m=re.fullmatch('(?:想上|想买)?([一-龥]{0,6}?)'+N+U+'([一-龥]{0,6}?)(?:一'+U+R+')?',c)
        if not m or m[1] and m[4]:return
        name=m[1] or m[4]
        if re.search('不|如果|约|每|或|另|至少|最多|取消|未|[一二三四五六七八九十两]',name):return
        if name and name in named:return
        named.add(name)
        tasks.append((name,number(m[2]),m[3]))
        if m[5]:
            if m[5]!=m[3]:return
            prices.append((m[5],name,amount(m[6],m[7])))
    if not cap or not 1<=len(tasks)==len(prices)<=4:return
    options=set()
    for perm in permutations(prices):
        rows=[]
        for (name,n,u),(v,label,(dim,p)) in zip(tasks,perm):
            if u!=v or dim!=cap[0] or name and label and name!=label:break
            rows.append((name or label,n,u,p))
        else:
            if len(set(r[0] for r in rows))==len(rows):options.add(tuple(sorted(rows)))
    if options:return cap,sorted(options)
def view(state):
    cap,options=state
    return sorted({cap[1]-sum(n*p for _,n,_,p in rows) for rows in options})
def revise(state,text,version,current):
    if version!=current:return 'STALE'
    m=re.fullmatch('([一-龥]{0,6}?)改成'+N+U,text)
    if not m:return 'UNKNOWN'
    cap,options=state
    if len(options)!=1:return 'ASK'
    rows=options[0]
    ids=[i for i,(name,n,u,p) in enumerate(rows) if u==m[3] and (not m[1] or m[1]==name)]
    if len(ids)!=1:return 'ASK'
    i=ids[0];name,n,u,p=rows[i]
    return cap,[rows[:i]+((name,number(m[2]),u,p),)+rows[i+1:]]
def schedule(events,notice,release):
    # Cents; all events are confirmed receipts. Two slots followed by one.
    seen={}
    for key,slot,value in events:
        if not key or type(slot)!=int or slot<0 or type(value)!=int or value<=0:return None
        if seen.setdefault(key,(slot,value))!=(slot,value):return None
    if type(release)!=bool or type(notice)!=bool:return None
    return [(i,j) for i in range(3) for j in range(i+2,5)
        if (release or 2 not in (i,i+1,j)) and
        26000+sum(v for k,v in seen.values() if k<=i)>=27000+15000*notice]
if __name__=='__main__':
    examples=[('周末有两个小时，练琴三次，每次45分钟',-15,30,'次'),('我手头有90块，三份午餐一份32块',-600,2600,'份'),('每节课40分钟，想上三节，只有90分钟',-30,10,'节')]
    for text,before,after,u in examples:
        assert trial(text) is None
        state=extract(text)
        assert view(state)==[before] and view(revise(state,'改成两'+u,1,1))==[after]
        assert revise(state,'改成两'+u,1,2)=='STALE' and view(state)==[before]
    count=0
    for cap in [100,105,110,115]:
        for seq in permutations([f'可用{cap}元','两份午餐','三份晚餐','每份20元','每份25元']):
            state=extract('，'.join(seq))
            assert view(state)==[(cap-115)*100,(cap-110)*100]
            assert revise(state,'改成两份',1,1)=='ASK'
            count+=1
    fixed=extract('可用110元，两份午餐，三份晚餐，每份午餐20元，每份晚餐25元')
    assert view(fixed)==[-500] and revise(fixed,'改成两份',1,1)=='ASK'
    assert view(revise(fixed,'晚餐改成两份',1,1))==[2000]
    for bad in ['只有90分钟，练琴三次，每次30元','可用90元，三份早餐一张20元','可用90元，两份午餐，每份10元，另付运费','可用90元，两份午餐，每份晚餐20元']:
        assert not extract(bad)
    print('replay 3, permutations',count)
    n=0
    for slot,value,notice,release in product(range(4),(900,1000,15999,16000),(False,True),(False,True)):
        event=('r',slot,value)
        expected=[]
        for i,j in [(0,2),(0,3),(0,4),(1,3),(1,4),(2,4)]:
            if not release and (i>0 or j==2):continue
            if i>=slot and value>=(16000 if notice else 1000):expected.append((i,j))
        assert schedule([event,event],notice,release)==expected
        assert schedule([event,('r',slot,value+1)],notice,release) is None
        n+=1
    print('timing and conflict',n)

# Passed 3 PF43 misses, 480 variants of ONE family, 4 rejects and 64 timing/conflict checks.
# Restricted templates only. Scheduling is a separate probe. No native or holdout claims.
