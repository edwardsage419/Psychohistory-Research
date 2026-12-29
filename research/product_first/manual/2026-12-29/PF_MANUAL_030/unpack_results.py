from pathlib import Path
from base64 import b64decode
from gzip import decompress
root=Path(__file__).parent
for p in root.glob('*.json.gz.b64'):
    (root/p.name.removesuffix('.gz.b64')).write_bytes(decompress(b64decode(p.read_bytes())))
