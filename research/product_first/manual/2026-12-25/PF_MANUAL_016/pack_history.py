from pathlib import Path
import hashlib,json,gzip,base64
p=Path(__file__).resolve().parent
sources=[*sorted((p/'history').glob('*')),p/'prior_replay/integration_results.json']
raw={s.name:base64.b64encode(s.read_bytes()).decode() for s in sources}
assert len(raw)==len(sources)
enc=json.dumps(raw,sort_keys=True,separators=(',',':')).encode()
z=base64.b64encode(gzip.compress(enc,mtime=0)).decode()
chunks=[]
for i in range(0,len(z),18000):
 q=p/f'evidence_{i//18000+1:02d}.json.gz.b64';q.write_text(z[i:i+18000]);chunks.append(q.name)
m={'classification':'PUBLIC_ORIGINAL_RESEARCH_HISTORY','chunks':chunks,'payload_sha256':hashlib.sha256(enc).hexdigest(),'files':{s.name:hashlib.sha256(s.read_bytes()).hexdigest() for s in sources}}
(p/'evidence_manifest.json').write_text(json.dumps(m,indent=2));print(len(sources),len(chunks))
