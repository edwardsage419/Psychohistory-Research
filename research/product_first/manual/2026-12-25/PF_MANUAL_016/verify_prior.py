from pathlib import Path
import json,hashlib
p=Path(__file__).resolve().parent;prior=p.parent/'pf15'
xs=json.loads((p/'prior_manifest.json').read_text())['files'];manifest=(prior/'artifact_manifest.json').read_bytes()
assert json.loads(manifest)==json.loads((p/'prior_manifest.json').read_bytes())
for x in xs:
 b=(prior/x['name']).read_bytes()
 assert len(b)==x['bytes'] and hashlib.sha256(b).hexdigest()==x['sha256'] and hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==x['blob'],x['name']
print(f'PF15 {len(xs)}/{len(xs)} verified')
