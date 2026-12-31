"""PF35 2026-12-31. Original public synthetic diagnostics, NOT_ADMITTED.
Run with CG12 8e7fd992 platform/future_model/src on PYTHONPATH.
Pass PF_MANUAL_034/results.json (89740a48) as argv[1].
Read-only research. No implicit currency, payment, save or release.
"""
import json, re, sys
from itertools import product
from psychohistory.local_schedule import Plan, solve

def budget(text):
    # Whole clauses only. Unsupported input stays unresolved.
    parts = re.split('[，,]', text.removesuffix('，够吗？'))
    m = re.fullmatch(r'(?:本月|本周|今天)(?:有|可用|预算)([0-9]+)元', parts[0])
    if not m or len(parts) not in (2,3):
        return None
    cap = int(m[1])
    caps = {cap}
    if len(parts)==3:
        p = re.fullmatch(r'(其中|另有)?([0-9]+)元未到账',parts[1])
        if not p:
            return None
        pending = int(p[2])
        if p[1]!='另有':
            if pending>cap:
                return None
            caps = {cap-pending} if p[1] else {cap-pending,cap}
    item = parts[-1]
    unit = re.fullmatch(r'买(两|一|二|三|四|五|[1-9][0-9]*)([把件本个])([一-龥]+)每\2([0-9]+)元',item)
    total = re.fullmatch(r'买([一-龥]+)共([0-9]+)元',item)
    single = re.fullmatch(r'买([一-龥]+)([0-9]+)元',item)
    if unit:
        n = int(unit[1]) if unit[1].isdigit() else dict(zip('两一二三四五',[2,1,2,3,4,5]))[unit[1]]
        cost = n*int(unit[4])
        name = unit[3]
    elif total or single:
        name, value = (total or single).groups()
        cost = int(value)
    else:
        return None
    if re.search('每|双|多|若|打|套装|百|千|万|半|单价|[一二三四五六七八九十两]|或|不|各|和|约|共|未|折|加|减|含|另',name):
        return None
    balances = sorted((c-cost)*100 for c in caps)
    return dict(balances=balances,ask='总额包含未到账款吗？' if balances[0]<0<=balances[-1] else None)

def residual(paid, sunday, held, busy, duration, price):
    # Two independent windows. A completed on Saturday, its reserve consumed.
    # B's former hold explicitly released. Sunday has independent commitments.
    if not 0<=paid<=500:
        return 'REVIEW'
    plan = Plan(currency='CNY',windows=[dict(day='周日',start=540,end=720,
        funds={'主卡':sunday*100},held={'主卡':held*100},busy=busy)],
        jobs=[dict(name='装裱',account='主卡',days=['周日'],cash=price*100,minutes=duration)])
    return solve(plan)['status']

if __name__=='__main__':
    data=json.load(open(sys.argv[1],encoding='utf8'))
    for group,x in data['budget'].items():
        for text,target,*_ in x['rows']:
            assert budget(text)['balances']==[target]
        print(group,len(x['rows']))
    for price,ask in [(250,False),(300,False),(301,True),(500,True),(501,False)]:
        r=budget(f'本月有500元，200元未到账，买画板{price}元')
        assert bool(r['ask'])==ask and r['balances']==[(300-price)*100,(500-price)*100]
    for phrase in ['买两把椅子每件300元','买两把椅子300元','买书架约100元','买书架100元另付运费20元']:
        assert budget('今天有500元，'+phrase) is None
    for n,price,cap in product(range(1,7),(1,99,300),(299,300,500)):
        r=budget(f'今天有{cap}元，买{n}本书每本{price}元')
        assert r['balances']==[(cap-sum([price]*n))*100]
    print('ambiguity 5, rejected 4, products 54')
    for row in data['history']:
        if row['paid'] is not None:
            assert not row['held'] and row['balances'][1]['remaining']==50000
            assert residual(row['paid']//100,500,0,[],60,240)=='SCHEDULED'
    print('three residual snapshots feasible')
    counts={}
    for args in product((200,260,310),(200,300,500),(0,100),([],[[600,660]],[[540,600]]),(60,120,180),(200,240,300)):
        paid,cash,held,busy,length,price=args
        # Independent minute-by-minute placement oracle.
        ok=price+held<=cash and any(all(t+length<=a or t>=b for a,b in busy)
                                     for t in range(540,721-length))
        status=residual(*args)
        assert status==('SCHEDULED' if ok else 'INFEASIBLE'),args
        counts[status]=counts.get(status,0)+1
    print(counts)

# Actual run, last line hashes the PF34 input.
# pending 5
# available 5
# unit_price 5
# total_price 5
# ambiguity 5, rejected 4, products 54
# three residual snapshots feasible
# {'SCHEDULED': 198, 'INFEASIBLE': 288}
# 7d95d048299367ea50e59c77e760019656325bd6d4ed331996372d9b3474a48a  results.json
# Limited grammar: other modifiers may be mistaken for names. No open-domain safety claim.
# Future integration must check version, payment identity, release and new consent before saving.
