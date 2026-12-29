"""Separate finite reference: enumerate admitted account allocations and free-grid choices.
Fixtures are original public development parameters, never independent holdout.
"""
from itertools import product,combinations
from resource30 import bounds
import json
from pathlib import Path
from time import perf_counter

def reference(wallet,spare,cap,occupied_mask,availability_mask,time_cap):
    # Enumerate actual allocations to each account and concrete subsets of the four time slots.
    cash=max(a+b for a in range(wallet+1) for b in range(spare+1) if a+b<=cap)
    permitted=[i for i in range(4) if availability_mask&(1<<i) and not occupied_mask&(1<<i)]
    choices=[len(c) for n in range(len(permitted)+1) for c in combinations(permitted,n) if len(c)<=time_cap]
    return cash,max(choices)*15,len(permitted)*15

def main():
    start=perf_counter();checked=bad_cash=bad_time=0;fail=[]
    for wallet,spare,cap,avail,used,time_cap in product(range(5),range(5),range(7),range(16),range(16),range(5)):
        rc,rt,free=reference(wallet,spare,cap,used,avail,time_cap)
        got=bounds(dict(cash=cap,time=time_cap*15),dict(wallet=wallet,spare=spare),free)
        checked+=1
        if got!=dict(cash_minor=rc,minutes=rt):fail.append([wallet,spare,cap,avail,used,time_cap,got,[rc,rt]])
        # deliberately weak baselines on the same declared facts: credit expected payment + ignore occupied slots.
        naive_cash=min(cap,wallet+spare+2)
        naive_time=min(time_cap,avail.bit_count())*15
        bad_cash+=int(naive_cash>rc);bad_time+=int(naive_time>rt)
    invalid=0
    for a,m,t in [({'cash':-1,'time':0},{'a':1},0),({'cash':1,'time':-1},{'a':1},0),({'cash':1,'time':0},{'a':-1},0),({'cash':1,'time':0},{'a':1},-1)]:
        try:bounds(a,m,t)
        except ValueError:invalid+=1
    result=dict(configurations=checked,matched=checked-len(fail),failures=fail,invalid_negative_rejected=invalid,
                weak_expected_receipt_cash_overstatement=bad_cash,weak_ignore_occupied_time_overstatement=bad_time,
                elapsed_seconds=round(perf_counter()-start,3),qualification='FINITE_ARITHMETIC_REFERENCE_SAME_AUTHOR_NO_PRODUCT_ACCURACY')
    Path(__file__).with_name('oracle30.json').write_text(json.dumps(result,indent=2))
    print(json.dumps(result));assert not fail and invalid==4
if __name__=='__main__':main()
