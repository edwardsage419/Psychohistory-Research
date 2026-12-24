import json,hashlib,os
from pathlib import Path
def check(p,x):
 b=p.read_bytes()
 return hashlib.sha256(b).hexdigest()==x['sha256'] and hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==x['blob']
base=Path(os.environ.get('PF_PRIOR_ROOT','/workspace/scratch/c12cdbd812fa'))
native=json.loads((base/'pf4/work/source_receipt.json').read_text())['source_files']
out={'native':{'count':len(native),'matches':sum(check(base/'pf4/repo'/x['path'],x) for x in native)}}
for k in range(9,14):
 p=base/f'pf{k}/work'
 xs=json.loads((p/'artifact_manifest.json').read_text())['files']
 out[f'pf{k}']={'count':len(xs),'matches':sum(check(p/x['name'],x) for x in xs)}
print(json.dumps(out,indent=2));assert all(x['count']==x['matches'] for x in out.values())
