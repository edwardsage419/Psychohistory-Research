"""Reconstruct archived UTF-8 evidence; verify exact bytes and refuse overwrite."""
import base64,gzip,hashlib,json
from pathlib import Path
root=Path(__file__).parent;out=root/'evidence';out.mkdir(exist_ok=True);count=0
for archive in sorted(root.glob('evidence_*.json.gz.b64')):
    for row in json.loads(gzip.decompress(base64.b64decode(archive.read_bytes()))):
        p=out/row['name'];assert p.parent==out and p.suffix=='.json'
        b=base64.b64decode(row['base64']);assert len(b)==row['bytes'] and hashlib.sha256(b).hexdigest()==row['sha256']
        with p.open('xb') as f:f.write(b)
        count+=1
assert count==5
print(count,'verified files')
