from pathlib import Path
import json,hashlib
p=Path(__file__).resolve().parent.parent/'pf14'
def verify(p,x):
 b=p.read_bytes()
 return hashlib.sha256(b).hexdigest()==x['sha256'] and hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==x['blob']
xs=json.loads((p/'artifact_manifest.json').read_text())['files']
z={'pf14':{'count':len(xs),'matches':sum(verify(p/x['name'],x) for x in xs)}}
print(json.dumps(z));assert z['pf14']['count']==z['pf14']['matches']
