# D_TZ_RECOVERY_08
NOT_ADMITTED. Recovery of previously reported D_TZ_REPLAY_06, not a new independent experiment. Governance main 5c72340f11930af54949be4b593030b5d42c6e51; AGENTS, v3.3, START_HERE, evaluation contract and N E read. Prior D HEAD 5ec3f5721695a28e4cbe4b6d7ffdbc6e6efa0e4d; manual PF65 118440d70fa80a8fc208eae07e3d23f5c6fc28cd; CG13 b1cad245356b0ef8f345d64af32a8336071e3b0a. Target returned 404.
Source https://www.iana.org/time-zones/releases/2026f (2026-10-27, checked 2027-01-02); Cuba remains UTC−4 until November 7 2027. Source tags https://github.com/eggert/tz/blob/2026e/northamerica and https://github.com/eggert/tz/blob/2026f/northamerica; license https://github.com/eggert/tz/blob/2026f/LICENSE (public domain per prior review, not independently fetched this round). Full archive download attempted this round: curl error 6 DNS. Full source hashes unknown. Prior reported projection hashes ed2e9db28bd8346c39edabd2b93b2c36712d65fec2a7e7d7db56671eafc70c15 and 3364a65ad28f6c44eda0b81173e083cc0b9a45ae5eed8fee5d5f25baa93f2161; prior reported 8/8, not rerun this round. Projection simplifies transition times and must not be used near transitions or outside tested dates. Entity America/Havana; relation local to UTC; units minutes; population applicable civil timezone; invalidated by rule changes. Synthetic appointments, no personal facts. PF-P/M research input, PF-F retain original version, no native evaluation.
Recovered script from attached D_TZ_replay.py:
```python
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from pathlib import Path
import tempfile, subprocess, hashlib
rows={'2026e':[(2012,'max','Nov','Sun>=1',0,'S'),(2013,'max','Mar','Sun>=8',1,'D')], '2026f':[(2012,'2025','Nov','Sun>=1',0,'S'),(2013,'2026','Mar','Sun>=8',1,'D'),(2027,'max','Nov','Sun>=1',0,'S'),(2028,'max','Mar','Sun>=8',1,'D')]}
with tempfile.TemporaryDirectory() as tmp:
 p=Path(tmp); zones={}
 for v,rr in rows.items():
  s=''.join(f'Rule Cuba {a} {b} - {m} {d} 0:00s {h}:00 {l}\n' for a,b,m,d,h,l in rr)+'Zone America/Havana -5:00 Cuba C%sT\n'
  f=p/v; f.write_text(s); out=p/(v+'out'); subprocess.run(['zic','-b','fat','-d',str(out),str(f)],check=True)
  with (out/'America/Havana').open('rb') as stream: zones[v]=ZoneInfo.from_file(stream)
  print(v,'projection_sha256',hashlib.sha256(f.read_bytes()).hexdigest())
 cases=[(2026,10,15,0),(2026,11,2,-60),(2027,1,15,-60),(2027,3,1,-60),(2027,4,1,0),(2027,7,15,0),(2027,11,8,0),(2027,12,15,0)]
 for y,m,d,e in cases:
  t=datetime(y,m,d,9); a,b=[t.replace(tzinfo=z).astimezone(timezone.utc) for z in zones.values()]; delta=int((b-a).total_seconds()/60); print(t.date(),e,delta); assert delta==e
 print('8/8')
```
Prior reported expected and actual deltas 0,-60,-60,-60,0,0,0,0. Current run new numerical denominator 0. No strong spreadsheet or native test. Next PF56 denominator/scope, fallback provenance audit. Zero new cost.
