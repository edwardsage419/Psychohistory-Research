"""Same input, strict quantity spans, endpoint eligibility kept separate."""
from collections import Counter
import json
from time import perf_counter

from psychohistory.decision_query import _model, replay, RawTurn
from psychohistory.frontier import Frontier
from verify_cg09 import DEV


def compare():
    _, registry = _model()
    results = []
    cache = Frontier()
    timer = Counter()
    # Author labels for a secondary diagnostic only. The public fixtures use
    # explicit ASCII quantities followed by exactly one of these three units.
    import re
    for index,(family,texts,expected) in enumerate(DEV):
        raw = [RawTurn(t, f"{index:032x}", i+1, i, 0) for i,t in enumerate(texts)]
        gold = {(i,*m.span()) for i,t in enumerate(texts)
                for m in re.finditer(r"[0-9]+(?:[.][0-9]+)?(?:人民币|小时|分钟)", t)}
        spans = set()
        start = perf_counter()
        for i,t in enumerate(raw):
            [batch] = registry.propose(t)
            for item in batch["candidates"]:
                if part := item.get("parts",{}).get("quantity"):
                    spans.add((i,part["span"]["start"],part["span"]["end"]))
        timer["model"] += perf_counter()-start
        start = perf_counter()
        q = replay(raw,revision=len(raw))
        timer["symbolic"] += perf_counter()-start
        start = perf_counter()
        for _ in range(2):
            assert replay(raw,revision=len(raw),frontier=cache) == q
        timer["cached_twice"] += perf_counter()-start
        answer = q["outcomes"]["@joint"]
        # The frozen model has no decision head. A conservative hybrid
        # requires exact agreement between its spans and the symbolic path.
        parsed = set()
        for e in q["semantic_ir"]["events"]:
            i = e["source"]
            a,b = e["span"]
            if e.get("rule") in ("guard","reported",None):
                continue
            for m in re.finditer(r"[0-9]+(?:[.][0-9]+)?(?:人民币|小时|分钟)",texts[i][a:b]):
                parsed.add((i,a+m.start(),a+m.end()))
        hybrid = answer if parsed and spans == parsed else "UNKNOWN"
        results.append(dict(family=family, model_hits=len(spans & gold), model_extra=len(spans-gold),
                            gold=len(gold), symbolic=answer, expected=expected, hybrid=hybrid,
                            always_unknown="UNKNOWN", candidates=q["semantic_ir"]["candidate_count"],
                            asked=bool(q.get("question"))))
    return dict(rows=results, seconds=timer, hits=cache.hits, misses=cache.misses,
                correct={arm:sum(r[arm]==r["expected"] for r in results)
                         for arm in ("symbolic","always_unknown","hybrid")})


if __name__ == "__main__":
    print(json.dumps(compare(),ensure_ascii=False,indent=2))
