"""Check where walk bounds lose route identity, using only author fixtures."""
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import call, create_conversation_root, DIGEST, ROOT

ROUTE = re.compile(r"必须离(?P<destination>[\u4e00-\u9fff]{1,12})步行[零一二三四五六七八九十百两\d]+分钟以内")
CASES = (
    ("generic", "必须步行十五分钟以内。"),
    ("station", "必须离车站步行十五分钟以内。"),
    ("clinic", "必须离诊所步行十分钟以内。"),
    ("conditional", "如果下雨，必须离车站步行十五分钟以内。"),
    ("reported", "房东说必须离车站步行十五分钟以内。"),
    ("question", "必须离车站步行十五分钟以内吗？"),
    ("disjunction", "必须离车站步行十五分钟以内或乘车五分钟。"),
    ("two_routes", "必须离车站步行十五分钟以内，必须离诊所步行十分钟以内。"),
    ("quoted_requirement", "这句话“必须离车站步行十五分钟以内”是旧广告。"),
)
MEASURES = {("步行", "车站"): 12, ("步行", "诊所"): 16}


def qualified_route(text, frame):
    source = frame["source"]
    match = ROUTE.fullmatch(source)
    if not match or text != source + "。":
        return None
    quantity = frame.get("quantity_expression", {})
    if (frame["guard"] or frame.get("qualifier") or frame["actor"] or frame["scope"]
            or frame["subject"] or frame["ambiguous_subject"] or not frame["hard"]
            or frame["epistemic"] != "ASSERTED" or frame["operator"] != "<="
            or quantity.get("unit") != "minute" or quantity.get("kind") != "scalar"
            or quantity.get("lower") is None or quantity["lower"] != quantity["upper"]):
        return None
    return {"route": ["步行", match["destination"]], "max_minutes": quantity["lower"],
            "destination_span": list(match.span("destination")), "authority": "NONE"}


def classify(hub, name, text):
    state = call(hub, "start", question=text)
    turn = state["semantic"]["turns"][-1]
    frame_rows = []
    for frame in turn["frames"]:
        candidate = qualified_route(text, frame)
        frame_rows.append({"source": frame["source"], "operator": frame["operator"], "epistemic": frame["epistemic"],
                           "guarded": bool(frame["guard"]), "native_field": frame.get("native_field"),
                           "research_candidate": candidate})
    call(hub, "end", state)
    return {"case": name, "frames": frame_rows, "native_claims": [claim["field"] for claim in state["claims"]]}


def reference_controls(routes):
    """Isolate which active confirmed routes can be referenced by a correction."""
    station = ("步行", "车站")
    clinic = ("步行", "诊所")
    controls = (
        ("explicit_station", station, routes, [station]),
        ("ambiguous_omission", None, routes, []),
        ("withdrawn_station", station, {clinic: routes[clinic]}, []),
        ("omission_after_withdrawal", None, {clinic: routes[clinic]}, [clinic]),
        ("different_destination", ("步行", "学校"), routes, []),
    )
    results = []
    for name, reference, active, expected in controls:
        possible = [route for route in active if reference is None or reference == route]
        bound = possible if len(possible) == 1 else []
        assert bound == expected, name
        results.append({"case": name, "possible": possible, "unique": bound, "authority": "NONE"})
    return results


def main():
    with TemporaryDirectory() as directory:
        hub = create_conversation_root(Path(directory), candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)
        rows = [classify(hub, *case) for case in CASES]
    routes = {tuple(row["research_candidate"]["route"]): int(row["research_candidate"]["max_minutes"])
              for case in rows for row in case["frames"] if row["research_candidate"]}
    assert routes == {("步行", "车站"): 15, ("步行", "诊所"): 10}
    decisions = [{"route": route, "identity_preserved_pass": minutes <= routes[route],
                  "dropped_identity_pass": min(MEASURES.values()) <= max(routes.values())}
                 for route, minutes in MEASURES.items()]
    assert decisions[0]["identity_preserved_pass"]
    assert not decisions[1]["identity_preserved_pass"] and decisions[1]["dropped_identity_pass"]
    print(json.dumps({"cases": rows, "illustrative_threshold_counterexample": decisions,
                      "reference_controls": reference_controls(routes)}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
