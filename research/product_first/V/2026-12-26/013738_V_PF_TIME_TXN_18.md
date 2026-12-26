# V_PF_TIME_TXN_18 v0.1 archival recovery
2026-12-26 UTC. Original public synthetic mechanism, no private data. Frozen CG11 9b2695b698ad9a7ce69807cc0fb28f29a41bf28c; main 5c72340f11930af54949be4b593030b5d42c6e51; V parent 46417e6d13af03bf757ed863647867a951032a77. Contract blob 84e3beea7c4dfcfc0ca07314a6aea06d68be5de6.
Reexecuted original script: 6/6 SQLite 3.46.1. Oracle H=1 or W>=E. Negative split commit allows replay. PF-R resource occupancy, PF-P cancellation, PF-F recovery. In-memory simulated verification, no native CG11 or private holdout, NOT_ADMITTED. Zero added fees, quota unknown.
```python
import sqlite3
# Frozen expectations: unverified and injected failures leave (5,1); success (11,0).
# Negative control: split commits leave (5,0), allowing replay at day 8.
def run(t, verified, fail=0, split=False):
    c=sqlite3.connect(':memory:')
    c.executescript('create table s(w int); insert into s values(5); create table tomb(e int); insert into tomb values(10);')
    if verified:
        try:
            c.execute('begin immediate')
            if split:
                c.execute('delete from tomb where e<=?',(t,)); c.commit(); raise RuntimeError()
            c.execute('update s set w=max(w,?)',(t,))
            if fail==1: raise RuntimeError()
            c.execute('delete from tomb where e<=(select w from s)')
            if fail==2: raise RuntimeError()
            c.commit()
        except RuntimeError: c.rollback()
    w=c.execute('select w from s').fetchone()[0]
    n=c.execute('select count(*) from tomb').fetchone()[0]
    replay=not n and max(w,8)<10
    c.close()
    return w,n,replay
cases=[((365,False),(5,1,False)),((11,True,1),(5,1,False)),((11,True,2),(5,1,False)),((11,True),(11,0,False)),((9,True),(9,1,False)),((11,True,0,True),(5,0,True))]
for args,expected in cases:
    actual=run(*args); assert actual==expected,(args,actual,expected); print(args,actual)
print('6/6; SQLite',sqlite3.sqlite_version)
```
Next: file-backed process kill and reopen, then error classification.