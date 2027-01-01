"""PF36 2027-01-01 public synthetic research only. Python 3.12 stdlib.
Parent PF35 38a5ae86; CG12 #80 unchanged. NOT_ADMITTED.
One account, integer cents. Opening is net of prior expenses, never a new receipt.
Discount in tenths on goods only. Fees once. Refund is for earlier purchase.
Stable IDs required. No real permissions, identity resolution or production storage.
Run python PF36.py. Do not use -O.
"""
from itertools import product
from fractions import Fraction
import sqlite3, tempfile, json
from pathlib import Path

def remaining(opening, events, held, n, price, rate, fee):
    if any(type(x)!=int or x<0 for x in (opening,held,n,price,rate,fee)) or rate>10 or not n:
        return None
    seen={}
    for key,amount,status in events:
        if not key or type(amount)!=int or amount<0 or status not in ('pending','settled'):
            return None
        if key in seen and seen[key]!=(amount,status):
            return None
        seen[key]=(amount,status)
    cost,rem=divmod(n*price*rate,10)
    if rem: return None
    return opening+sum(v for v,state in seen.values() if state=='settled')-held-cost-fee

def test():
    counts=[0,0]
    for paid,income,refund,held,n,p,rate,fee in product(
        (20000,26000,31000),(0,10000),(False,True),(0,8000),(1,2,3),
        (9000,15000,27000),(8,9,10),(0,500)):
        events=[('new',income,'settled'),('refund',20000,'settled' if refund else 'pending')]
        actual=remaining(50000-paid,events*2,held,n,p,rate,fee)
        total=sum(Fraction(p*rate,10) for _ in range(n))
        expected=50000+income+20000*refund-(paid+held+total+fee)
        assert actual==expected
        counts[int(actual<0)]+=1
    print('enough, short',counts)
    assert remaining(10,[('a',1,'pending'),('a',1,'settled')],0,1,1,10,0) is None
    assert remaining(10,[],0,1,1,9,0) is None
    # Versioned synthetic plan projections only. Explicit consent bound to reviewed tuple.
    with tempfile.TemporaryDirectory() as t:
        path=Path(t)/'demo.db'
        db=sqlite3.connect(path)
        db.execute('create table versions(v integer primary key, body text)')
        def save(review,current,confirm,fail=False):
            if confirm is not True or review!=current:return False
            v,paid,day,amount,available=current
            if amount>available or day not in ('Sat','Sun'):return False
            with db:
                db.execute('begin immediate')
                last=db.execute('select v,body from versions order by v desc limit 1').fetchone()
                if (last[0] if last else 0)!=v:return False
                if last and json.loads(last[1])[1]!=paid:return False
                db.execute('insert into versions values (?,?)',(v+1,json.dumps(current)))
                if fail:raise RuntimeError
            return True
        for paid in (20000,26000,31000):
            with db: db.execute('delete from versions')
            free=remaining(50000-paid,[('new',10000,'settled')],0,1,0,10,0)
            old=(0,paid,'Sat',24000,free)
            new=(1,paid,'Sun',24000,free)
            assert save(old,old,True)
            assert not save(old,new,True) and not save(new,new,False)
            bad=(1,paid+1,'Sun',24000,free)
            assert not save(bad,bad,True)
            try:save(new,new,True,True)
            except RuntimeError:pass
            assert save(new,new,True) and not save(new,new,True)
            db.close()
            db=sqlite3.connect(path)
            assert [json.loads(x[0]) for x in db.execute('select body from versions order by v')]==[list(old),list(new)]
            print('reopened',paid,free-24000)
        db.close()
if __name__=='__main__': test()

# Restricted full-clause extraction. No guess for unspecified refund status.
import re
def read(text):
    m=re.fullmatch(r'上月结余(\d+)元，本月新到账(\d+)元，退款(\d+)元(已到账|未到账)，预留(\d+)元，买(\d+)件每件(\d+)元，商品打([1-9])折，另收手续费(\d+)元',text)
    if not m:return None
    a,b,c,state,h,n,p,d,f=m.groups()
    return remaining(int(a)*100,[('income',int(b)*100,'settled'),('refund',int(c)*100,
        'settled' if state=='已到账' else 'pending')],int(h)*100,int(n),int(p)*100,int(d),int(f)*100)
if __name__=='__main__':
    t='上月结余240元，本月新到账100元，退款200元未到账，预留80元，买2件每件150元，商品打9折，另收手续费5元'
    assert read(t)==-1500 and read(t.replace('未到账','已到账'))==18500
    for other in ('在途','据说已到账','状态未知',''):
        assert read(t.replace('未到账',other)) is None
    print('language 2 exact, 4 unresolved')
# Results 815 sufficient, 481 short; reopened cents 16000/10000/5000.
# Controlled review inputs only; storage test does not independently verify funds.
