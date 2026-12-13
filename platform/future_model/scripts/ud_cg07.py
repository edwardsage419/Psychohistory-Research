"""UD Chinese GSD r2.17 dev. Use only public diagnostics, never decision supervision."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
from psychohistory.decision_syntax_zh import parse_syntax

raw = Path(sys.argv[1]).read_bytes()
digest = hashlib.sha256(raw).hexdigest()
assert digest == '09374c8361400861a536ae94a1d7710e1cdd72285c32b9764d94d2d956b4ae02'
model = json.loads(Path('models/v15_ud_zh.json').read_text())
stats = Counter()
seen = set()
for block in raw.decode().strip().split('\n\n'):
    tokens = [line.split('\t') for line in block.splitlines() if line.split('\t')[0].isdigit()]
    text = ''.join(t[1] for t in tokens)
    stats['rows'] += 1
    if text in seen:
        stats['duplicates'] += 1
        continue
    seen.add(text)
    pred = parse_syntax(text,model)
    spans = [(0,0)]
    for t in tokens:
        start = spans[-1][1]
        spans.append((start,start+len(t[1])))
    edges = [(0,0)] + [(t['start'],t['end']) for t in pred]
    arcs = {edges[i]: (edges[t['head']],t['upos']) for i,t in enumerate(pred,1)}
    stats['predicted'] += len(pred)
    for i,t in enumerate(tokens,1):
        stats['gold'] += 1
        head,tag = arcs.get(spans[i],(None,None))
        stats['span'] += head is not None
        stats['arc'] += head == spans[int(t[6])]
        if t[3] == 'NUM':
            stats['NUM'] += 1
            stats['num_with_head'] += tag == 'NUM' and head == spans[int(t[6])]
        elif t[1] in {'一些','少數','多數','若干'}:
            stats[t[1]] += 1
print(json.dumps(dict(sha256=digest, unique=len(seen), counts=stats),ensure_ascii=False))
