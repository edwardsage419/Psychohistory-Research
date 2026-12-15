"""Additional read-only profile. Keep original ledger results separate."""
import asyncio
import json
from evaluate_v07_public import (CORPORA, V09_PREFIX, ROOT, bind, coverage_row,
                                 gold_claims, load_corpus, replay_api)


async def profile():
    hits, links, values = [], [], []
    async with replay_api(V09_PREFIX, ROOT) as api:
        for corpus in CORPORA:
            for episode in load_corpus(*corpus):
                for index, turn in enumerate(episode["turns"]):
                    text = turn["text"]
                    view = (await api.request("turn", {**bind(view), "text": text, "use_local_model": False})
                            if index else await api.request("start", {"question": text, "use_local_model": False}))
                    graph = view["semantic"].get("proposals", {"nodes": []})
                    nodes = [n for n in graph["nodes"] if n["turn"] == index]
                    claims = [dict(n, span=dict(zip(("start", "end"), n["span"]))) for n in nodes]
                    claims.extend(f for n in nodes for f in n["fields"])
                    for gold in gold_claims(turn):
                        score = coverage_row(gold, text, claims, [], [], [])
                        if score["revision_operation"]:
                            links.append((gold["source"], score["revision_link_present"]))
                        for k, item in score["numeric"].items():
                            values.append(item["native_field_value_match"])
                            if values[-1]:
                                hits.append((gold["source"], k, gold["field"], item["native_typed_match"]))
    return dict(values=sum(values), denominator=len(values), matches=hits, possible_links=links)


if __name__ == "__main__":
    print(json.dumps(asyncio.run(profile()), ensure_ascii=False, indent=2))
