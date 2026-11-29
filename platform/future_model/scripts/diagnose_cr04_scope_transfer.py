"""Measure phase-label transfer and named-constraint identity in the native host."""
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import call, create_conversation_root
from diagnose_cr04_scope_narrowing import ACCURACY, BUDGET, FIELDS, NARROWING, anchor

STAGE_PAIRS = {("正式交付", "试验阶段"), ("正式上线", "内部试运行"),
               ("正式验收", "预演阶段")}
STAGE_EDIT = re.compile(
    r"(?:(?P<subject>方案[甲乙])的)?(?P<metric>准确率|预算|步行上限)"
    r"(?:的要求|这项要求|这项底线)?(?:仅用于|只用于|只适用于)(?P<included>[\u4e00-\u9fff]{2,8})[，,]"
    r"(?P<excluded>[\u4e00-\u9fff]{2,8}?)(?:不套用这个底线|不适用|不执行这项要求)[。.]?"
)
OPTIONS = "我该选「方案甲」，还是「方案乙」？"
NAMED_ACCURACY = OPTIONS + "方案甲准确率必须不低于九成。方案乙准确率必须不低于八成。"
MIXED_ACCURACY = OPTIONS + ACCURACY + "方案甲准确率必须不低于八成。"
CASES = (
    ("launch", ACCURACY, "准确率仅用于正式上线，内部试运行不适用。", True),
    ("acceptance", BUDGET, "预算这项底线只适用于正式验收，预演阶段不执行这项要求。", True),
    ("delivery", ACCURACY, "准确率的要求仅用于正式交付，试验阶段不套用这个底线。", True),
    ("unseen_pair", ACCURACY, "准确率仅用于正式签收，沙盒阶段不适用。", True),
    ("explicit_named_identity", NAMED_ACCURACY, "方案甲的准确率仅用于正式上线，内部试运行不适用。", True),
    ("omitted_subject", NAMED_ACCURACY, "准确率仅用于正式上线，内部试运行不适用。", False),
    ("named_cannot_use_global", MIXED_ACCURACY, "方案乙的准确率仅用于正式上线，内部试运行不适用。", False),
    ("named_cannot_use_other_metric", OPTIONS + BUDGET, "方案甲的准确率仅用于正式上线，内部试运行不适用。", False),
    ("reversed_pair", ACCURACY, "准确率仅用于内部试运行，正式上线不适用。", False),
    ("crossed_pair", ACCURACY, "准确率仅用于正式上线，试验阶段不适用。", False),
    ("contradiction", ACCURACY, "准确率仅用于正式上线，内部试运行也适用。", False),
)


def choose(text, view, *, preserve_subject):
    match = STAGE_EDIT.fullmatch(text)
    if not match or (match["included"], match["excluded"]) not in STAGE_PAIRS:
        return None
    subject = (match["subject"] or "") if preserve_subject else ""
    if subject and not any(item["label"] == subject and item["status"] == "CONFIRMED" for item in view["options"]):
        return None
    matches = [item for item in view["claims"]
               if item["kind"] == "constraint" and item["field"] == FIELDS[match["metric"]]
               and item["subject"] == subject and item["status"] not in {"WITHDRAWN", "SUPERSEDED", "DISMISSED"}]
    if len(matches) != 1 or matches[0]["status"] != "USER_CONFIRMED":
        return None
    return matches[0], match


def run(root):
    hub = create_conversation_root(root)
    rows = {}
    for name, initial, text, expected in CASES:
        view = call(hub, "start", question=initial)
        view = call(hub, "confirm", view,
                    claim_ids=[item["id"] for item in view["claims"] if item["kind"] == "constraint"],
                    option_ids=[item["id"] for item in view["options"]])
        proposed = choose(text, view, preserve_subject=True)
        before = {item["id"]: item["status"] for item in view["claims"]}
        current = call(hub, "turn", view, text=text)
        assert before == {item["id"]: item["status"] for item in current["claims"] if item["id"] in before}
        assert current["analysis"] is None
        result = None
        if proposed:
            claim, match = proposed
            assert before[claim["id"]] == "USER_CONFIRMED"
            result = {key: anchor(text, *match.span(key)) for key in ("metric", "included", "excluded")}
            assert all(text[slice(*item["span"])] == item["source"] for item in result.values())
        native = current["semantic"]["turns"][-1].get("scope_narrowing_candidates", [])
        assert len(native) == bool(result)
        if result:
            assert native[0]["prior_claim_id"] == claim["id"]
            assert native[0]["authority"] == "NONE"
            for key, expected_anchor in result.items():
                item = native[0][key]
                assert item["source"] == expected_anchor["source"]
                assert [item["span"]["start"], item["span"]["end"]] == expected_anchor["span"]
        rows[name] = {"expected": expected, "restricted_text_match": bool(NARROWING.fullmatch(text)),
                      "subject_dropped": choose(text, view, preserve_subject=False) is not None,
                      "subject_preserved": result,
                      "native_claims_before": [[item["field"], item["subject"], item["status"]] for item in view["claims"]]}
        call(hub, "end", current)
    positives = [row for row in rows.values() if row["expected"]]
    negatives = [row for row in rows.values() if not row["expected"]]
    return {"cases": rows, "positives": len(positives), "negatives": len(negatives),
            "preserved_matches": sum(bool(row["subject_preserved"]) for row in positives),
            "preserved_false_proposals": sum(bool(row["subject_preserved"]) for row in negatives),
            "dropped_false_proposals": sum(row["subject_dropped"] for row in negatives)}


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        print(json.dumps(run(Path(directory)), ensure_ascii=False, indent=2))
