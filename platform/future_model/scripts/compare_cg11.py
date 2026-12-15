"""Author ablation on the frozen inputs. No model updates or model-generated labels."""
import json
import re
from time import perf_counter
import tracemalloc

from psychohistory.decision_query import _model, RawTurn, replay
from psychohistory.decision_conversation import ConversationHub
from verify_cg11 import CASES


def compare():
    _, registry = _model()
    rows = []
    for index, (texts, expected, _, _) in enumerate(CASES):
        raw = [RawTurn(t, f"{index:032x}", i+1, i, 0) for i,t in enumerate(texts)]
        row = dict(index=index, expected=expected, resources={})

        def run(name, fn):
            tracemalloc.start()
            start = perf_counter()
            result = fn()
            row["resources"][name] = dict(ms=1000*(perf_counter()-start), peak=tracemalloc.get_traced_memory()[1])
            tracemalloc.stop()
            return result

        old = run("rules", lambda: replay(raw, revision=len(raw)))
        row["rules"] = old.get("outcomes",{}).get("@joint","UNKNOWN")

        def symbolic():
            host = ConversationHub()
            view = host.start(texts[0], release=True)
            for text in texts[1:]:
                view = host.turn(**{k:view[k] for k in ("session_id","session_instance","revision")},text=text)
            return view["semantic"]["trial"]

        trial = run("host", symbolic)
        row["symbolic"] = trial["answer"]
        row["statistical"] = row["constant"] = "UNKNOWN"
        spans = set()
        for i, batch in enumerate(run("model", lambda: [registry.propose(t)[0] for t in raw])):
            for c in batch["candidates"]:
                if q := c.get("parts",{}).get("quantity"):
                    spans.add((i,q["span"]["start"],q["span"]["end"]))
        # Independent description of quantity spans for this author set only.
        gold = {(i,*m.span()) for i,t in enumerate(texts) for m in
                re.finditer(r"[0-9一二三四五六七八九十]+(?:到[0-9一二三四五六七八九十]+)?(?:人民币|小时|分钟)?",t)}
        row.update(matches=len(spans & gold), total=len(gold), extra=len(spans-gold))

        def agree():
            needed = set()
            for e in trial.get("evidence",[]):
                anchors = e["anchors"]
                if not anchors:
                    return "UNKNOWN"
                first, last = anchors[0], anchors[-1]
                end = (last["unit"] or last)["span"]["end"]
                needed.add((e["field"][5],first["span"]["start"],end))
            return trial["answer"] if needed and needed == spans else "UNKNOWN"

        row["hybrid"] = run("agreement", agree)
        rows.append(row)
    return rows


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2))
