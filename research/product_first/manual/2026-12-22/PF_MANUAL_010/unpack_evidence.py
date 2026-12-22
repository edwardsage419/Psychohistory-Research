"""Decode archived JSON evidence; refuse overwrite; verify SHA256 and size."""
import base64,gzip,hashlib,json
from pathlib import Path
root=Path(__file__).parent
packed=json.loads(gzip.decompress(base64.b64decode((root/'evidence.json.gz.b64').read_bytes())))
out=root/'evidence'
out.mkdir(exist_ok=True)
for row in packed:
    p=out/row['name']
    assert p.parent==out and p.suffix=='.json'
    b=base64.b64decode(row['base64'])
    assert len(b)==row['bytes'] and hashlib.sha256(b).hexdigest()==row['sha256']
    with p.open('xb') as f:f.write(b)
print(len(packed),'verified files')
