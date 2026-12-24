from pathlib import Path
import hashlib,json,gzip,base64
p=Path(__file__).parent
names=sorted(x.name for x in p.iterdir() if x.is_file() and (x.name.startswith(('initial_','pre_')) or 'freeze' in x.name) and x.name!='pack_evidence.py')
raw={n:base64.b64encode((p/n).read_bytes()).decode() for n in names};enc=json.dumps(raw,sort_keys=True,separators=(',',':')).encode();z=base64.b64encode(gzip.compress(enc,mtime=0)).decode()
chunks=[]
for i in range(0,len(z),18000):
 f=p/f'evidence_{i//18000+1:02d}.json.gz.b64';f.write_text(z[i:i+18000]);chunks.append(f.name)
m={'classification':'PUBLIC_ORIGINAL_RESEARCH_HISTORY','chunks':chunks,'payload_sha256':hashlib.sha256(enc).hexdigest(),'files':{n:hashlib.sha256((p/n).read_bytes()).hexdigest() for n in names}}
(p/'evidence_manifest.json').write_text(json.dumps(m,indent=2));print(len(names),len(chunks))
