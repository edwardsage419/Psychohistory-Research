# V_PF_RESOURCE_DELTA_VALIDITY_25 v0.1
Original synthetic inputs and original code authorized for public research. Contract blob 84e3beea7c4d; main 5c72340f1193; frozen CG11 9b2695b698ad. Independent arithmetic: A=600 B=200; release d must be positive, authorized and <= B. A invariant. Unknown authorization pauses. Expected totals frozen in cases before execution. SQLite 3.46.1 actual 6/6 protected, 1/1 negative control (aggregate 300 instead of 800). PF-R reservation ownership, PF-P cancellation isolation, PF-F authorization and revision interface. Simulated authorization, no concurrent revision or native candidate validation. NOT_ADMITTED; native NOT_RUN; private holdout NOT_OBTAINED; device and life effect NOT_RUN; cost 0; quota unknown. Next: cross-period cash and unsettled refunds; reconcile six pending reports. Git DNS failed; connector read succeeded.
```python
import sqlite3
cases=[(100,True,'OK',700),(200,True,'OK',600),(500,True,'REJECT',800),(100,False,'REJECT',800),(100,None,'UNKNOWN',800),(-100,True,'REJECT',800)]
for d,auth,expected,total in cases:
    db=sqlite3.connect(':memory:')
    db.executescript("CREATE TABLE r(plan TEXT PRIMARY KEY, used INTEGER CHECK(used>=0)); INSERT INTO r VALUES('A',600),('B',200);")
    if auth is None: status='UNKNOWN'
    elif not auth or d<=0: status='REJECT'
    else:
        n=db.execute('UPDATE r SET used=used-? WHERE plan=? AND used>=?',(d,'B',d)).rowcount
        status='OK' if n else 'REJECT'
    actual=db.execute('SELECT sum(used) FROM r').fetchone()[0]
    assert (status,actual)==(expected,total)
    assert db.execute("SELECT used FROM r WHERE plan='A'").fetchone()[0]==600
    print(d,auth,status,actual)
db=sqlite3.connect(':memory:'); db.execute('CREATE TABLE ledger(used INTEGER CHECK(used>=0))'); db.execute('INSERT INTO ledger VALUES(800)'); db.execute('UPDATE ledger SET used=used-500 WHERE used>=500'); actual=db.execute('SELECT used FROM ledger').fetchone()[0]; assert actual==300; print('negative control',actual)
print('SQLite',sqlite3.sqlite_version,'7/7')
```
