from pathlib import Path
from base64 import b64decode
from gzip import decompress
p=Path(__file__).parent
(p/'results27.json').write_bytes(decompress(b64decode((p/'results27.json.gz.b64').read_bytes())))
