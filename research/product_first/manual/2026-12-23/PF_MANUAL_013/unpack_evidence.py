"""Rebuild public research evidence, verifying aggregate and per-file hashes."""
import json, gzip, base64, hashlib
from pathlib import Path
p=Path(__file__).parent;m=json.loads((p/'evidence_manifest.json').read_text())
raw=gzip.decompress(base64.b64decode(''.join((p/n).read_text() for n in m['parts'])))
assert hashlib.sha256(raw).hexdigest()==m['sha256']
dest=p/'evidence';dest.mkdir(exist_ok=True)
for name,item in json.loads(raw).items():
    assert Path(name).name==name
    data=item['content'].encode()
    assert hashlib.sha256(data).hexdigest()==item['sha256']
    (dest/name).write_bytes(data)
print('verified',len(m['contents']))
