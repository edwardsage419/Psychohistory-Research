"""Replay public previous probes on the PF30 facade; source bytes remain unchanged."""
from pathlib import Path
from tempfile import TemporaryDirectory
import os,subprocess,sys
previous=Path(os.environ.get('PF_PREVIOUS_ROOT','/workspace/scratch/51f7552c2a90'))
replace={27:('workspace27','UnifiedSession','product26','KnowledgeRiskHistory'),
         28:('session28','CoordinationSession','product28','CoordinationHistory'),
         29:('session29','ReconciliationSession','product29','ReconciliationHistory')}
for n,(sm,sc,pm,pc) in replace.items():
    with TemporaryDirectory() as d:
        f=Path(d)/f'probe{n}.py';s=(previous/f'pf{n}'/f'probe{n}.py').read_text()
        s=s.replace(f'from {sm} import {sc}',f'from session30 import LiveResourceSession as {sc}').replace(f'from {pm} import {pc}',f'from product30 import LiveResourceHistory as {pc}')
        f.write_text(s);subprocess.run([sys.executable,str(f)],check=True)
