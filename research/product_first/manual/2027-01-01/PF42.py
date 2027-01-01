"""PF42 2027-01-01 original synthetic diagnostics. NOT_ADMITTED.
Run beside PF41.py with PYTHONPATH for CG13 b1cad245. Read-only, current cash only.
D 1763d469 motivates approval versus receipt. Units cents, currency unknown.
"""
import ast,re
from pathlib import Path
from itertools import permutations,product
from collections import Counter
from tempfile import TemporaryDirectory
from psychohistory.local_desk import Desk
rules={
 'cap':r'(?:本月有|这月一共|本周可用|本月可用|今天可用)([0-9]+)元',
 'part':r'(其中|含|里面有|另有)?([0-9]+)元(未到账|没到账|还没收到|下周才到|明天到账|退款已批准但未到账)',
 'sum':r'(?:买)?(?:书架|一双鞋|台灯|背包)([0-9]+)元',
 'unit':r'买(两把椅子|两套桌椅|三本书|两张票|半打杯子|一打杯子)(?:，)?(每把|单价|一把|每套|每本|每张|每个)([0-9]+)元',
 'ask':r'够吗|现在够吗'}
sizes={'两把椅子':(2,'把'),'两套桌椅':(2,'套'),'三本书':(3,'本'),'两张票':(2,'张'),'半打杯子':(6,'个'),'一打杯子':(12,'个')}
def parse(t):
    if len(t)>2000 or re.search(r'[0-9]{10}|[？?。].',t):return
    facts={}
    for piece in re.finditer(r'[^，,？?。]+(?:，一把[0-9]+元)?',t):
        hits=[(k,m) for k,r in rules.items() if (m:=re.fullmatch(r,piece[0]))]
        if len(hits)!=1:return
        k,m=hits[0]
        if k in facts:return
        facts[k]=(m.groups(),piece.span(),piece[0])
    if 'cap' not in facts or ('unit' in facts)==('sum' in facts):return
    cap=int(facts['cap'][0][0])
    if 'unit' in facts:
        name,u,v=facts['unit'][0]
        n,measure=sizes[name]
        if u!='单价' and u[-1]!=measure:return
        cost=n*int(v)
    else:cost=int(facts['sum'][0][0])
    net={cap-cost}
    if 'part' in facts:
        relation,value,state=facts['part'][0]
        p=int(value)
        if relation!='另有':
            if p>cap or '可用' in facts['cap'][2]:return
            net={cap-p-cost} if relation else net|{cap-p-cost}
    return sorted(v*100 for v in net),facts,min(net)<0<=max(net)

if __name__=='__main__':
 cases=next(ast.literal_eval(n.value) for n in ast.parse(Path(__file__).with_name('PF41.py').read_text()).body if isinstance(n,ast.Assign) and n.targets[0].id=='cases')
 grid=[]
 for state,price,rel in product(['未到账','下周才到','退款已批准但未到账'],[299,300,301,500,501],['其中','另有']):
    for parts in permutations(['本月有500元',rel+'200元'+state,'买背包%d元'%price]):
        grid.append(('，'.join(parts)+'，现在够吗？',100*((300 if rel=='其中' else 500)-price)))
 with TemporaryDirectory() as folder:
    d=Desk(Path(folder)/'demo')
    for group in (cases,grid):
        counts=Counter()
        for t,y in group:
            s=d.run({'op':'open'})
            q=d.run(dict(op='ask',session=s['session'],revision=s['revision'],text=t))['trial']
            v=q.get('dimensions',{}).get('cash',{}).get('remaining')
            counts['unknown' if q['status']=='UNKNOWN' else 'exact' if v==y and q['status']==('TOTAL_ONLY' if y>=0 else 'INSUFFICIENT') else 'wrong']+=1
            result=parse(t)
            assert result and result[0]==[y],t
            assert all(t[a:b]==raw for _,(a,b),raw in result[1].values())
        print(len(group),counts)
 for p in [300,301,500,501]:
    b,_,ask=parse(f'本月有500元，200元未到账，买台灯{p}元，够吗？')
    assert b==[(300-p)*100,(500-p)*100] and ask==(300<p<=500)
 for extra in ['其中200元已到账','200元退款已批准','其中600元未到账','如果能借200元','本月有600元','其中200元未到账，另有200元未到账']:
    assert parse('本月有500元，'+extra+'，买背包400元') is None
 for bad in ['半打杯子每张100元','一打杯子每个约100元','三本书每张100元','两套桌椅每把100元']:
    assert parse('今天可用500元，买'+bad) is None
 print('ambiguity 4 rejection 10')
 for name,n in [('半打杯子',6),('一打杯子',12)]:
    for p in (40,41,42,83,84,100):
        assert parse(f'今天可用500元，买{name}每个{p}元')[0]==[100*(500-sum([p]*n))]
 print('unit boundaries 12')
# CG13 exact/unknown 8/8 and 25/155. PF42 exact 16 and 180.
# Limited lexicon and whole clauses; no generalization, persistence or future forecast.
# Span checks validate slicing only. Ask flag applies to yes/no, not exact balance.
