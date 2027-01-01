"""PF43 2027-01-01. Synthetic public research, NOT_ADMITTED.
One current resource pool, same currency, one possible later receipt.
Aggregate totals only. No calendar, probabilities, authorization or persistence.
"""
import re
from decimal import Decimal
amount=r'([0-9]{1,7}(?:\.[0-9]{1,2})?)(元|小时|分钟)'
def convert(x,u):
    n=Decimal(x)*{'元':100,'小时':60,'分钟':1}[u]
    if n!=int(n):raise ValueError()
    return ('cash' if u=='元' else 'time'),int(n)
def read(t):
    if len(t)>1500:return
    cap={};used={};pending=None;items={};evidence=[]
    for part in re.finditer('[^，,。？]+',t):
        c=part[0].strip()
        evidence.append((part.span(),part[0]))
        if c in ('够吗','现在够吗'):continue
        if m:=re.fullmatch('(?:可用|能花|预算|有空|空出)'+amount,c):
            k,v=convert(*m.groups())
            if k in cap:return
            cap[k]=v
        elif m:=re.fullmatch(r'另有([0-9]{1,7})元(明天|下周)(?:才到|预计到账)',c):
            if pending:return
            pending=(100*int(m[1]),m[2])
        elif m:=re.fullmatch(r'(?:买|学|做|安排)?([1-9][0-9]{0,2}|两|三|半打|一打)([本节次张台件把个套盒]?)([一-龥]{1,12}?)每([本节次张台件把个套盒])'+amount,c):
            n,u,name,each,x,unit=m.groups()
            if re.search('每|共|另|不|约|或|和|含|如果|最多|至少|[一二三四五六七八九十两]',name):return
            if n.endswith('打'):
                if u or each!='个':return
            elif u!=each:return
            count=int(n) if n.isdigit() else {'两':2,'三':3,'半打':6,'一打':12}[n]
            k,v=convert(x,unit)
            item=items.setdefault(name,(count,each,set()))
            if item[:2]!=(count,each) or k in item[2]:return
            item[2].add(k)
            used[k]=used.get(k,0)+count*v
        else:return
    if not used or cap.keys()!=used.keys() or pending and 'cash' not in cap:return
    now={k:cap[k]-used[k] for k in cap}
    later=now.copy()
    if pending:later['cash']+=pending[0]
    return now,later,evidence
def trial(t):
    try:return read(t)
    except ValueError:return None
# Frozen prefix sha256 8708f38f5030635c5e34b95fdad664764d49032eac65da3934c951d8db786cd2
from itertools import permutations
from collections import Counter
if __name__=='__main__':
    fixtures=[
    ('预算400元，买三盒滤芯每盒135元',{'cash':-500}),
    ('买半打玻璃瓶每个18元，能花100元',{'cash':-800}),
    ('有空2小时，学三节陶艺每节45分钟',{'time':-15}),
    ('安排两次保洁每次1.5小时，空出180分钟',{'time':0}),
    ('可用80元，买两本画册每本39.50元',{'cash':100}),
    ('周末有两个小时，练琴三次，每次45分钟',{'time':-15}),
    ('我手头有90块，三份午餐一份32块',{'cash':-600}),
    ('每节课40分钟，想上三节，只有90分钟',{'time':-30})]
    for t,y in fixtures:
        z=trial(t)
        print(t,'unknown' if not z else z[0]==y)
    stats=Counter()
    for minutes in (100,120,150):
        for seq in permutations(['可用260元','另有60元下周才到',f'有空{minutes}分钟','学三节素描每节100元','学三节素描每节40分钟']):
            t='，'.join(seq)
            a,b,spans=trial(t)
            assert a==dict(cash=-4000,time=minutes-120) and b==dict(cash=2000,time=minutes-120)
            assert all(t[i:j]==s for (i,j),s in spans)
            stats[min(b.values())>=0]+=1
    print(stats)
    for t in ['预算90元，买两本画册每张40元','有空2小时，学三节陶艺每节0.01小时','可用100元，买两件衬衣每件80元，另有100元明天才到，另有100元明天才到','预算100元，买两件衬衣每件50元，买三件衬衣每件20元','预算100元，买两件衬衣每件50元，买两件衬衣每件50元','预算100元，买两件衬衣每件50元，另加运费']:
        assert trial(t) is None,t
    print('guards 6')
    # Optional matched CG13 comparison with PYTHONPATH=new13
    import sys
    if 'compare' in sys.argv:
        from psychohistory.local_desk import Desk
        from tempfile import TemporaryDirectory
        from pathlib import Path
        with TemporaryDirectory() as path:
            d=Desk(Path(path)/'demo')
            for t,y in fixtures:
                s=d.run(dict(op='open'))
                q=d.run(dict(op='ask',session=s['session'],revision=s['revision'],text=t))['trial']
                print(q['status'],{k:v.get('remaining') for k,v in q.get('dimensions',{}).items()})
# Run python PF43.py. Optional compare using CG13 b1cad245 src.
# CG13 ordered outputs (cash cents/time minutes): total 26500, unknown,
# unknown, total 90, unknown, unknown, total 5800, unknown. 0 exact.
# PF43 first five exact, last three unknown. Author tests, not holdout.
# 360 permutations of one family pass; if settled 240 sufficient, 120 short.
# Six conflicts rejected. Spans check slicing only. All fixtures fictional.
# No general item identification; conditional amounts assume unchanged resources.
