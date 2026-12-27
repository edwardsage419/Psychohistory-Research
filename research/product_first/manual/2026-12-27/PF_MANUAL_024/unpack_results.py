from pathlib import Path
import base64,gzip,sys,hashlib
p=Path(__file__).with_name('results24.json.gz.b64')
raw=gzip.decompress(base64.b64decode(p.read_text()))
dest=Path(sys.argv[1]) if len(sys.argv)>1 else p.with_name('results24.json')
dest.write_bytes(raw)
print(str(dest),len(raw),hashlib.sha256(raw).hexdigest())
