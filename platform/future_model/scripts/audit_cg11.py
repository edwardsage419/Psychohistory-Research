"""Replay public annotations through the actual instance API without confirmation."""
import asyncio
import json
from evaluate_v07_public import (CORPORA, ROOT, V09_PREFIX, bind, coverage_row,
                                 gold_claims, load_corpus, replay_api, span, overlaps)


async def audit():
    traces = []
    async with replay_api(V09_PREFIX, ROOT) as api:
        for episode_id, episode in enumerate(e for c in CORPORA for e in load_corpus(*c)):
            seen = set()
            for i, turn in enumerate(episode["turns"]):
                text = turn["text"]
                view = await api.request("turn" if i else "start", {
                    **({**bind(view), "text": text} if i else {"question": text}),
                    "use_local_model": False})
                fresh = [c for c in view["claims"] if c["id"] not in seen]
                seen.update(c["id"] for c in fresh)
                sem = view["semantic"]
                raw = sem["turns"][-1]
                lex = [c for c in raw["candidates"] if c["kind"] == "quantity"]
                nodes = [n for n in sem.get("proposals", {}).get("nodes", []) if n["turn"] == i]
                rows = []
                for g in gold_claims(turn):
                    s = coverage_row(g, text, fresh, raw["obligations"], raw["unknowns"], lex)
                    fields = [f for n in nodes for f in n["fields"]]
                    p = coverage_row(g, text, fields, [], [], [])["numeric"]
                    causes = set()
                    for key, v in s["numeric"].items():
                        if not v["lexical_value_match"]:
                            causes.add("quantity")
                        elif v["lexical_typed_match"] is False:
                            causes.add("unit_or_scale")
                        if not p[key]["native_field_value_match"]:
                            causes.add("incomplete_candidates")
                        elif not v["native_field_value_match"]:
                            causes.add("host_projection")
                    for k, cause in [("revision_link_present","antecedent"),("other_subject_retained","entity"),
                                     ("condition_retained","scope"),("comparison_retained","role")]:
                        if s[k] is False:
                            causes.add(cause)
                    if not s["matched_claim_count"]:
                        causes.add("no_native_anchor")
                    if not s["numeric"]:
                        causes.add("numeric_inapplicable")
                    target = span(g, text)
                    rows.append(dict(gold=g, score=s, proposed=p, flags=sorted(causes),
                                     nodes=[n["id"] for n in nodes if overlaps(n["span"],target)]))
                traces.append(dict(episode=episode_id, turn=i, text=text, annotations=rows,
                                   nodes=nodes, fresh=[{k:c.get(k) for k in ("source","field","value","unit","status","supersedes")} for c in fresh],
                                   host=view["state"], analysis=bool(view.get("analysis")),
                                   trial=sem.get("trial"), permission="no_confirmation"))
    assert len(traces)==64 and sum(len(t["annotations"]) for t in traces)==167
    return traces


if __name__ == "__main__":
    print(json.dumps(asyncio.run(audit()), ensure_ascii=False, separators=(",",":")))
