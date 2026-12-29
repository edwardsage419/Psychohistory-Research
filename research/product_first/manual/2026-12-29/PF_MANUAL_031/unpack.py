from pathlib import Path
import gzip,base64
p=Path(__file__).resolve().parent
(p/'dependency_map.json').write_bytes(gzip.decompress(base64.b64decode((p/'dependency_map.json.gz.b64').read_bytes())))
