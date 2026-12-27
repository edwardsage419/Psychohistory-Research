from pathlib import Path
import hashlib,json,gzip,base64
p=Path(__file__).resolve().parent
src={x.name:x for x in sorted((p/'history').glob('*')) if x.is_file()}
for name in ('prior_replay','gateway_replay','pf20_replay'):
    for x in (p/name).glob('*'):
        if x.is_file():src[name+'__'+x.name]=x
raw={n:base64.b64encode(s.read_bytes()).decode() for n,s in src.items()}
enc=json.dumps(raw,sort_keys=True,separators=(',',':')).encode();z=base64.b64encode(gzip.compress(enc,mtime=0)).decode();chunks=[]
for q in p.glob('evidence_*.json.gz.b64'):q.unlink()
for i in range(0,len(z),18000):
    q=p/f'evidence_{i//18000+1:02d}.json.gz.b64';q.write_text(z[i:i+18000]);chunks.append(q.name)
m={'classification':'PUBLIC_ORIGINAL_RESEARCH_HISTORY','chunks':chunks,'payload_sha256':hashlib.sha256(enc).hexdigest(),'files':{n:hashlib.sha256(s.read_bytes()).hexdigest() for n,s in src.items()}}
(p/'evidence_manifest.json').write_text(json.dumps(m,indent=2));print(len(src),len(chunks))
