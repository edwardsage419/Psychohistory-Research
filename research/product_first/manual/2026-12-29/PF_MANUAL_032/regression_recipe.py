"""Replay inherited public probes in a separate temporary directory with PF32 facade/session."""
from pathlib import Path
from tempfile import TemporaryDirectory
import os,subprocess,sys
previous=Path(os.environ.get('PF_PREVIOUS_ROOT','/workspace/scratch/51f7552c2a90'))
pf30=Path(os.environ.get('PF30_ROOT',str(Path(__file__).resolve().parents[1]/'pf30')))
out=Path(__file__).resolve().parent
pf31=Path(os.environ.get('PF31_ROOT',str(out.parent/'pf31')))
entries={27:(previous/'pf27','workspace27','UnifiedSession','product26','KnowledgeRiskHistory'),
         28:(previous/'pf28','session28','CoordinationSession','product28','CoordinationHistory'),
         29:(previous/'pf29','session29','ReconciliationSession','product29','ReconciliationHistory'),
         30:(pf30,'session30','LiveResourceSession','product30','LiveResourceHistory'),
         31:(pf31,'session31','ProductWindowSession','product31','ProductWindowHistory')}
for n,(root,sm,sc,pm,pc) in entries.items():
    with TemporaryDirectory() as d:
        f=Path(d)/f'probe{n}.py';s=(root/f'probe{n}.py').read_text()
        s=s.replace(f'from {sm} import {sc}',f'from session32 import ActionSession as {sc}').replace(f'from {pm} import {pc}',f'from product32 import ActionHistory as {pc}')
        f.write_text(s)
        r=subprocess.run([sys.executable,str(f)],capture_output=True,text=True)
        (out/f'regression{n}.log').write_text(r.stdout+r.stderr)
        print(n,r.returncode,r.stdout[-800:],r.stderr[-800:])
        if r.returncode:raise SystemExit(r.returncode)
