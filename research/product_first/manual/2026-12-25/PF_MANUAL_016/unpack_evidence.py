from pathlib import Path
import hashlib,json,base64,gzip,sys
p=Path(__file__).parent
m=json.loads((p/'evidence_manifest.json').read_text());raw=gzip.decompress(base64.b64decode(''.join((p/n).read_text() for n in m['chunks'])));assert hashlib.sha256(raw).hexdigest()==m['payload_sha256']
dst=Path(sys.argv[1]) if len(sys.argv)>1 else p/'historical_evidence';dst.mkdir(exist_ok=False)
for n,v in json.loads(raw).items():
 assert Path(n).name==n;b=base64.b64decode(v);assert hashlib.sha256(b).hexdigest()==m['files'][n];(dst/n).write_bytes(b)
print(len(m['files']))
