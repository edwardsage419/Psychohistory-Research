"""Recover exact initial/final large native replay artifacts as UTF-8 text."""
import json,gzip,base64,hashlib,sys
from pathlib import Path
R=Path(__file__).parent
FILES=('initial_results.json','final_results.json')
if '--unpack' in sys.argv:
    items=json.loads(gzip.decompress(base64.b64decode((R/'raw_replay.json.gz.b64').read_text())))
    assert set(items)==set(FILES);dest=R/'recovered';dest.mkdir(exist_ok=True)
    for f,t in items.items():
        (dest/f).write_text(t);print(f,hashlib.sha256((dest/f).read_bytes()).hexdigest())
else:
    items={f:(R/f).read_text() for f in FILES};data=json.dumps(items,ensure_ascii=False,separators=(',',':')).encode()
    (R/'raw_replay.json.gz.b64').write_text(base64.b64encode(gzip.compress(data,mtime=0)).decode()+'\n')
    for f,t in items.items():print(f,hashlib.sha256(t.encode()).hexdigest())
