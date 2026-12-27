from pathlib import Path
import json,hashlib
p=Path(__file__).resolve().parent;prior=p.parent/'pf21'
manifest=(p/'prior_manifest.json').read_bytes();assert manifest==(prior/'artifact_manifest.json').read_bytes()
receipt=json.loads((p/'repo_receipt.json').read_bytes())
assert hashlib.sha1(b'blob '+str(len(manifest)).encode()+b'\0'+manifest).hexdigest()==receipt['prior_manifest_blob']
xs=json.loads(manifest)['files'];remote=json.loads((p/'prior_remote.json').read_bytes());assert len(remote)==len(xs) and all(x['ok'] for x in remote)
for x in xs:
 b=(prior/x['name']).read_bytes()
 assert len(b)==x['bytes'] and hashlib.sha256(b).hexdigest()==x['sha256'] and hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==x['blob'],x['name']
print(f'PF21 {len(xs)}/{len(xs)} manifest files and manifest itself verified')
