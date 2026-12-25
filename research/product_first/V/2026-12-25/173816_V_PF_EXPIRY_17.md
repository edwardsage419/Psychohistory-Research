# V_PF_EXPIRY_17 v0.2 recovery archive
UTC 2026-12-25. Original synthetic public research; no private data. Re-executed original script, SQLite 3.46.1. Seven expected statuses frozen in assertions, all passed; final active sum 600, negative mathematical baseline accepts old 600. No new independent samples. Reference: expiry exclusive, max(device,floor), valid epoch, total <=1000. PF-R reservation, PF-P cancellation, PF-F recovery. Missing trust yields UNKNOWN; revoked rejects. Limitation: arbitrary device time can poison floor, cleanup ignores trust, no real clock evidence or atomic recovery proof. CG11 native NOT_RUN; private holdout NOT_OBTAINED; real device NOT_RUN; NOT_ADMITTED. Cost 0, quota unknown. Main 5c72340f11930af54949be4b593030b5d42c6e51; frozen CG11 9b2695b698ad9a7ce69807cc0fb28f29a41bf28c; contract blob 84e3beea7c4dfcfc0ca07314a6aea06d68be5de6. Direct git DNS failure. Next: transactional verified time update and rollback; backup error classification.

```python
import sqlite3
c=sqlite3.connect(':memory:')
c.executescript('create table state(w integer, epoch integer, trusted integer); insert into state values(5,1,1); create table requests(id text primary key, expiry integer, amount integer, active integer); insert into requests values("old",10,600,0);')
def cleanup(t):
 with c:
  c.execute('update state set w=max(w,?)',(t,))
  return c.execute('delete from requests where active=0 and expiry <= (select w from state)').rowcount
def reserve(i,e,a,t,epoch):
 with c:
  w,k,ok=c.execute('select * from state').fetchone()
  if not ok or w is None:return 'UNKNOWN'
  if epoch!=k:return 'REJECT'
  if max(w,t)>=e:return 'EXPIRED'
  c.execute('update state set w=max(w,?)',(t,))
  if c.execute('select 1 from requests where id=?',(i,)).fetchone():return 'REPLAY'
  if a+c.execute('select coalesce(sum(amount),0) from requests where active=1').fetchone()[0]>1000:return 'INSUFFICIENT'
  c.execute('insert into requests values(?,?,?,1)',(i,e,a));return 'OK'
def check(name,actual,expected):
 assert actual==expected,(name,actual,expected)
 print(name,actual)
check('early cleanup',cleanup(9),0)
check('expiry boundary',reserve('old',10,600,10,1),'EXPIRED')
assert cleanup(11)==1
check('clock rollback',reserve('old',10,600,8,1),'EXPIRED')
c.execute('update state set epoch=2');c.commit()
check('revoked',reserve('x',20,600,11,1),'REJECT')
c.execute('update state set w=null');c.commit()
check('unknown floor',reserve('x',20,600,11,2),'UNKNOWN')
c.execute('update state set w=11');c.commit()
check('fresh',reserve('new',20,600,11,2),'OK')
c.execute('update state set trusted=0,w=5');c.commit()
check('untrusted recovery',reserve('x',20,400,8,2),'UNKNOWN')
assert c.execute('select sum(amount) from requests where active=1').fetchone()[0]==600
assert 8<10 and 600<=1000
print('device-only baseline incorrectly accepts 600; sqlite',sqlite3.sqlite_version)
```
