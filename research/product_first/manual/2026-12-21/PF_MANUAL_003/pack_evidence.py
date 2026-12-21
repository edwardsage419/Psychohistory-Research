"""Pack full raw per-turn output in one UTF-8 Git-compatible text asset."""
import json,base64,gzip,hashlib
from pathlib import Path
ROOT=Path(__file__).parent
FILES=('initial_results.json','final_results_full.json','lifecycle_results.json')
def pack():
    texts={f:(ROOT/f).read_text() for f in FILES}
    payload=json.dumps(texts,ensure_ascii=False,separators=(',',':')).encode()
    blob=gzip.compress(payload,mtime=0)
    (ROOT/'raw_evidence.json.gz.b64').write_text(base64.b64encode(blob).decode()+'\n')
    print({f:hashlib.sha256(t.encode()).hexdigest() for f,t in texts.items()})
def unpack():
    payload=gzip.decompress(base64.b64decode((ROOT/'raw_evidence.json.gz.b64').read_text()))
    texts=json.loads(payload);assert set(texts)==set(FILES)
    output=ROOT/'recovered_evidence';output.mkdir(exist_ok=True)
    for f,t in texts.items():
        dest=output/f;dest.write_text(t)
        print(f,hashlib.sha256(dest.read_bytes()).hexdigest())
if __name__=='__main__':
    import sys
    unpack() if '--unpack' in sys.argv else pack()
