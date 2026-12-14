"""Only the public author examples cross the test boundary."""
import json
from pathlib import Path
from verify_cg09 import DEV, RawTurn, replay

rows = []
for name, turns, expected in DEV:
    sources = [RawTurn(t,"1"*32,i+1,i,0) for i,t in enumerate(turns)]
    result = replay(sources,revision=len(sources))
    rows.append([name, expected, result])
Path("../mobile/tests/portfolio.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2)+"\n")
