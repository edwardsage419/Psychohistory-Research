"""Compare scope-narrowing candidates against confirmed native antecedents."""
import json
import re
from tempfile import TemporaryDirectory
from pathlib import Path

from diagnose_cr04_revisions import call, create_conversation_root

FIELDS = {"准确率": "accuracy_min", "预算": "cost_max", "步行上限": "duration_walk_max"}
NARROWING = re.compile(
    r"(?P<metric>准确率|预算|步行上限)(?:的要求|这项要求|这项底线)?"
    r"(?:仅用于|只用于|只适用于)(?P<included>正式交付)[，,]"
    r"(?P<excluded>试验阶段)(?:不套用这个底线|不适用|不执行这项要求)[。.]?"
)
ACCURACY = "准确率必须不低于九成。"
WALK = "步行最多十五分钟。"
BUDGET = "预算五百元以内。"
FORM = "准确率的要求仅用于正式交付，试验阶段不套用这个底线。"
CASES = (
    ("accuracy", ACCURACY, True, FORM, ("准确率", "正式交付", "试验阶段")),
    ("budget", BUDGET, True, "预算这项底线只用于正式交付，试验阶段不适用。", ("预算", "正式交付", "试验阶段")),
    ("walk", WALK, True, "步行上限只适用于正式交付，试验阶段不执行这项要求。", ("步行上限", "正式交付", "试验阶段")),
    ("unconfirmed", ACCURACY, False, FORM, None),
    ("wrong_metric", BUDGET, True, FORM, None),
    ("ambiguous", ACCURACY + "准确率至少八成。", True, FORM, None),
    ("quoted", ACCURACY, True, f"「{FORM}」只是样稿。", None),
    ("reported", ACCURACY, True, "同事说" + FORM, None),
    ("inquiry", ACCURACY, True, FORM[:-1] + "？", None),
    ("contradiction", ACCURACY, True, "准确率仅用于正式交付，试验阶段也适用。", None),
    ("unspecified", ACCURACY, True, "准确率仅用于正式交付。", None),
    ("different_phases", ACCURACY, True, "准确率仅用于正式上线，内部试运行不适用。",
     ("准确率", "正式上线", "内部试运行")),
)


def anchor(text, start, end):
    return {"source": text[start:end], "span": [start, end]}


def candidate(text, claims):
    match = NARROWING.fullmatch(text)
    if not match:
        return None
    matching = [claim for claim in claims if claim["field"] == FIELDS[match["metric"]]
                and not claim["subject"].strip() and claim["kind"] == "constraint"
                and claim["status"] not in {"WITHDRAWN", "SUPERSEDED", "DISMISSED"}]
    if len(matching) != 1 or matching[0]["status"] != "USER_CONFIRMED":
        return None
    return {"field": matching[0]["field"], "prior_claim_id": matching[0]["id"], "authority": "NONE",
            **{key: anchor(text, *match.span(key)) for key in ("metric", "included", "excluded")}}


def run(root):
    hub = create_conversation_root(root)
    rows = {}
    for label, initial, confirmed, text, expected in CASES:
        view = call(hub, "start", question=initial)
        if confirmed:
            view = call(hub, "confirm", view, claim_ids=[view["claims"][0]["id"]])
        chosen = candidate(text, view["claims"])
        before = {claim["id"]: claim["status"] for claim in view["claims"]}
        if chosen:
            assert before[chosen.pop("prior_claim_id")] == "USER_CONFIRMED"
            for key in ("metric", "included", "excluded"):
                start, end = chosen[key]["span"]
                assert text[start:end] == chosen[key]["source"]
        revised = call(hub, "turn", view, text=text)
        assert revised["analysis"] is None
        assert before == {item["id"]: item["status"] for item in revised["claims"] if item["id"] in before}
        semantic = revised["semantic"]["turns"][-1]
        native = semantic.get("scope_narrowing_candidates", [])
        assert len(native) == bool(expected)
        if chosen:
            assert native[0]["authority"] == "NONE"
            for key in ("metric", "included", "excluded"):
                item = native[0][key]
                assert item["source"] == chosen[key]["source"]
                assert [item["span"]["start"], item["span"]["end"]] == chosen[key]["span"]
        rows[label] = {"expected": expected, "candidate": chosen, "native_edits": semantic["edits"],
                       "recognition_only": bool(NARROWING.fullmatch(text)),
                       "verification": [item["reason"] for item in semantic["obligations"]]}
        call(hub, "end", revised)
    positive = [row for row in rows.values() if row["expected"] is not None]
    negative = [row for row in rows.values() if row["expected"] is None]
    exact = sum(row["candidate"] and tuple(row["candidate"][key]["source"]
                                         for key in ("metric", "included", "excluded")) == row["expected"]
                for row in positive if row["candidate"])
    return {"cases": rows, "positives": len(positive), "negatives": len(negative), "bound_exact": exact,
            "unbound_false_proposals": sum(row["recognition_only"] for row in negative),
            "bound_false_proposals": sum(row["candidate"] is not None for row in negative)}


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        print(json.dumps(run(Path(directory)), ensure_ascii=False, indent=2))
