"""PF41 2027-01-01. Synthetic public development, NOT_ADMITTED.
Run PYTHONPATH=src python PF41.py from platform/future_model at CG13
b1cad245356b0ef8f345d64af32a8336071e3b0a. Also run on CG12 8e7fd992.
PF34 probe 89740a48 repeated on CG13: 20 exact, 3 paid moves scheduled.
Only Desk.run. No live accounts. Values in cents, no inferred currency.
"""
from psychohistory.local_desk import Desk
from pathlib import Path
from tempfile import TemporaryDirectory
from collections import Counter
import json
cases=[
 ('本月有500元，其中200元未到账，买书架400元，够吗？',-10000),
 ('这月一共500元，里面有200元没到账，书架400元，够吗？',-10000),
 ('书架400元，本月有500元，其中200元未到账，够吗？',-10000),
 ('本月有500元，含200元未到账，买书架400元，够吗？',-10000),
 ('本月有500元，其中200元下周才到，买书架400元，够吗？',-10000),
 ('本月有500元，其中200元还没收到，买书架400元，够吗？',-10000),
 ('本月可用500元，另有200元未到账，买书架400元，够吗？',10000),
 ('本周可用500元，买两把椅子每把300元，够吗？',-10000),
 ('本周可用500元，买两把椅子单价300元，够吗？',-10000),
 ('本周可用500元，买两把椅子，一把300元，够吗？',-10000),
 ('本周可用500元，买两把椅子每把250元，够吗？',0),
 ('本周可用500元，买三本书每本180元，够吗？',-4000),
 ('本周可用500元，买两张票每张300元，够吗？',-10000),
 ('本周可用500元，买一双鞋300元，够吗？',20000),
 ('本周可用500元，买两套桌椅每套300元，够吗？',-10000),
 ('本周可用500元，买半打杯子每个100元，够吗？',-10000)]
with TemporaryDirectory() as tmp:
 d=Desk(Path(tmp)/'demo')
 counts=Counter()
 for i,(t,y) in enumerate(cases):
    s=d.run(dict(op='open'))
    r=d.run(dict(op='ask',session=s['session'],revision=s['revision'],text=t))
    assert not r['authorized'] and not r['generation']
    q=r['trial']
    status=q['status']
    value=q.get('dimensions',{}).get('cash',{}).get('remaining')
    label=('unknown' if status=='UNKNOWN' else 'false_yes' if y<0 and status=='TOTAL_ONLY'
           else 'exact' if value==y and status==('TOTAL_ONLY' if y>=0 else 'INSUFFICIENT') else 'other')
    counts[label]+=1
    print(i+1,status,value,label)
 print(counts)

# Post-diagnostic adapter. Keep normalized text separate. No writes.
import re
def candidate(t):
    pair=re.fullmatch(r'本周可用([0-9]+)元，买一双鞋([0-9]+)元，够吗？',t)
    if pair:return f'本周可用{pair[1]}元，买鞋共{pair[2]}元，够吗？'
    m=re.fullmatch(r'本周可用([0-9]+)元，买([两三四])([把套])(椅子|桌椅)(单价|每把|每套|，一把)([0-9]+)元，够吗？',t)
    if not m:return t
    cap,n,unit,item,role,p=m.groups()
    if (unit,item) not in [('把','椅子'),('套','桌椅')] or role!='单价' and role[-1]!=unit:return t
    return f'本周可用{cap}元，买{item}共{dict(两=2,三=3,四=4)[n]*int(p)}元，够吗？'
with TemporaryDirectory() as tmp:
 d=Desk(Path(tmp)/'demo')
 def test(t,y):
    s=d.run(dict(op='open'))
    q=d.run(dict(op='ask',session=s['session'],revision=s['revision'],text=candidate(t)))['trial']
    return q['status']==('TOTAL_ONLY' if y>=0 else 'INSUFFICIENT') and q.get('dimensions',{}).get('cash',{}).get('remaining')==y
 print('adapter',sum(test(t,y) for t,y in cases))
 grid=[(f'本周可用500元，买{n}套桌椅每套{p}元，够吗？',(500-sum([p]*i))*100) for i,n in enumerate('两三四',2) for p in (100,125,166,167,250,251)]
 print('sets',sum(test(t,y) for t,y in grid),len(grid))
 for x in ['两套桌椅每把300元','两套桌椅共300元','两套桌椅每套约300元','两套桌椅每套300元另付运费']:
    t=f'本周可用500元，买{x}，够吗？'
    assert candidate(t)==t
# CG12 exact 3 unknown 3 false_yes 9 other 1. CG13 exact 8 unknown 8
# (2,3,5,9,10,14,15,16), false_yes 0. Unknown may carry partial numbers.
# After targeted rewrite exact 12; unresolved 2,3,5,16. Set grid 18/18.
# Four guards check unchanged input only. No generalization claim.
# For production use typed unit relations and original spans, not rewritten evidence.
