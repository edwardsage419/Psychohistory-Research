# V_PF_REPLAY_16 v0.2 — independent rerun 2026-12-24 UTC
Original synthetic public diagnostic, no private inputs. Frozen CG11 9b2695b698ad9a7ce69807cc0fb28f29a41bf28c. Main 5c72340f11930af54949be4b593030b5d42c6e51; V prewrite 6710a2281f5957915113625214d5e8e93bfed104. Contract blob 84e3beea7c4dfcfc0ca07314a6aea06d68be5de6. Native NOT_RUN (direct Git DNS failure); independent holdout NOT_OBTAINED; NOT_ADMITTED. Zero new cost; quota unknown.
Actual rerun SQLite 3.46.1: [('RELEASED',0),('CONFLICT',0),('OK',600),('REJECT',600),('RELEASED',600),('UNKNOWN',600)]; delete baseline OK 600. Six of six expected state/amount pairs. Baseline uses current epoch, not exact old authorization envelope. All OperationalError at BEGIN mapped to UNKNOWN in this prototype; not production error classification.
PF-R active sum only; PF-P cancellation restores shared capacity; PF-F terminal identity prevents delayed reactivation. Interface id, amount, status, epoch. Next: expiry and cleanup with trusted time; backup: distinguish busy from other errors. SQLite reference https://www.sqlite.org/c3ref/busy_timeout.html.
Complete rerun script:
```python
import sqlite3,tempfile
from pathlib import Path
expected=[('RELEASED',0),('CONFLICT',0),('OK',600),('REJECT',600),('RELEASED',600),('UNKNOWN',600)]
with tempfile.TemporaryDirectory() as d:
 p=Path(d)/'test.db'; a=sqlite3.connect(p,isolation_level=None,timeout=0); b=sqlite3.connect(p,isolation_level=None,timeout=0)
 a.executescript('CREATE TABLE r(id TEXT PRIMARY KEY, amount INTEGER, status TEXT); CREATE TABLE auth(epoch INTEGER); INSERT INTO auth VALUES(1);')
 def total(): return a.execute("SELECT coalesce(sum(amount),0) FROM r WHERE status='ACTIVE'").fetchone()[0]
 def reserve(c,i,x,e):
  try: c.execute('BEGIN IMMEDIATE')
  except sqlite3.OperationalError: return 'UNKNOWN'
  try:
   old=c.execute('SELECT amount,status FROM r WHERE id=?',(i,)).fetchone()
   if e!=c.execute('SELECT epoch FROM auth').fetchone()[0]: result='REJECT'
   elif old: result=old[1] if old[0]==x else 'CONFLICT'
   elif x<=0 or x+c.execute("SELECT coalesce(sum(amount),0) FROM r WHERE status='ACTIVE'").fetchone()[0]>1000: result='REJECT'
   else: c.execute("INSERT INTO r VALUES(?,?,'ACTIVE')",(i,x)); result='OK'
   c.commit(); return result
  except: c.rollback(); raise
 def release(i):
  a.execute("UPDATE r SET status='RELEASED' WHERE id=?",(i,)); return a.execute('SELECT status FROM r WHERE id=?',(i,)).fetchone()[0]
 assert reserve(a,'A',600,1)=='OK'; release('A')
 results=[]
 def record(s): results.append((s,total()))
 record(reserve(b,'A',600,1)); record(reserve(b,'A',400,1)); record(reserve(b,'B',600,1)); a.execute('UPDATE auth SET epoch=2'); record(reserve(b,'A',600,1)); record(release('A')); a.execute('BEGIN IMMEDIATE'); record(reserve(b,'C',100,2)); a.rollback()
 assert results==expected,(results,expected)
 print(sqlite3.sqlite_version,results)
 a.execute("DELETE FROM r WHERE id='A'"); release('B'); print('delete baseline',reserve(b,'A',600,2),total()); assert total()==600
 a.close(); b.close()
```
