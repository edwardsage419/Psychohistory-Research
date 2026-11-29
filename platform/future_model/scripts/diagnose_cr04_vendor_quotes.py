"""Compare literal, nearest, and source-qualified repair quote binding."""

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import DIGEST, ROOT, call, create_conversation_root
from psychohistory.decision_vendor_quotes import repair_mentions


PRIOR = "修旧相机大约五百，买二手相机费用还未知。想把拍摄质量维持住。"
REPORT = "维修店说要七百，但还没有书面报价。"
NEAR = "修甲相机大约五百。修乙相机大约六百。"
REPAIR = "修旧相机"


@dataclass(frozen=True)
class Probe:
    name: str
    report: str
    target: str | None = None
    origin: str = "PRIOR_UNIQUE"
    currency: str | None = "CNY"
    value: str | None = "700"
    prior: str = PRIOR
    scope: str = "REPORTED"
    evidence: str = "UNSPECIFIED"
    intervening: str | None = None


CASES = (
    Probe("public_s12", REPORT, REPAIR, currency=None, evidence="NO_WRITTEN_QUOTE_REPORTED"),
    Probe("same_report_with_currency", "维修店说要七百元，但还没有书面报价。", REPAIR,
          evidence="NO_WRITTEN_QUOTE_REPORTED"),
    Probe("oral", "维修店口头报价七百元。", REPAIR, evidence="ORAL_QUOTE_REPORTED"),
    Probe("oral_with_postposed_absence", "维修店口头说要七百元，不过还没有书面报价。", REPAIR,
          evidence="NO_WRITTEN_QUOTE_REPORTED"),
    Probe("written_report", "维修店给了书面报价七百元。", REPAIR, evidence="WRITTEN_QUOTE_REPORTED"),
    Probe("written_conflict", "维修店给了书面报价七百元，但还没有书面报价。", REPAIR,
          evidence="CONFLICTING_DOCUMENT_REPORTS"),
    Probe("written_conflict_weak_boundary", "维修店给了书面报价七百元；没有书面报价。", REPAIR,
          evidence="CONFLICTING_DOCUMENT_REPORTS"),
    Probe("yuan_corresponding_signs", "维修店说要人民币七百元。", REPAIR),
    Probe("usd", "维修店说要七百美元。", REPAIR, currency="USD"),
    Probe("usd_code", "维修店说要USD 700。", REPAIR, currency="USD"),
    Probe("conflicting_currency", "维修店说要人民币七百美元。", REPAIR, currency=None),
    Probe("dollar_symbol", "维修店说要＄700。", REPAIR, currency=None),
    Probe("fractional", "维修店报价十二点五六元。", REPAIR, value="12.56"),
    Probe("no_prior_repair", "维修店说要七百元。", prior="考虑买二手相机。"),
    Probe("explicit_no_prior", "维修店说修旧相机要七百元。", REPAIR, "EXPLICIT", prior="考虑买二手相机。"),
    Probe("explicit_among_competing", "维修店说修甲相机要七百元。", "修甲相机", "EXPLICIT", prior=NEAR),
    Probe("explicit_new_device", "维修店说维修镜头要七百元。", "维修镜头", "EXPLICIT"),
    Probe("competing_plans", "维修店说要七百元。", prior=NEAR),
    Probe("coordinate_ambiguous", "维修店说要七百元。", prior="比较修甲相机和修乙相机。"),
    Probe("prior_report_cannot_ground", "维修店说要七百元。", prior="小林说修旧相机大约五百元。"),
    Probe("prior_quoted_example", "维修店说要七百元。", prior="举例说「修旧相机大约五百元」。"),
    Probe("prior_rejected", "维修店说要七百元。", prior="我不修旧相机。"),
    Probe("prior_guard", "维修店说要七百元。", prior="如果有配件，修旧相机大约五百元。"),
    Probe("prior_suffix_guard", "维修店说要七百元。", prior="修旧相机；前提是有配件。"),
    Probe("prior_question", "维修店说要七百元。", prior="修旧相机大约五百元？"),
    Probe("current_competing_repair", "考虑修乙相机。维修店说要七百元。", prior="修甲相机。"),
    Probe("no_skip_past_budget", "维修店说要七百元。", intervening="预算最多八百元。"),
    Probe("adjacent_independent_budget", "维修店说要七百元。", REPAIR, prior=PRIOR + "预算最多八百元。"),
    Probe("conditional_report", "如果有配件，维修店说要七百元。", scope="CONDITIONAL"),
    Probe("conditional_weak_boundary", "如果有配件；维修店说要七百元。", scope="CONDITIONAL"),
    Probe("conditional_suffix", "维修店说要七百元；如果有配件。", scope="CONDITIONAL"),
    Probe("conditional_explicit_identity", "如果有配件，维修店说修旧相机要七百元。", REPAIR, "EXPLICIT",
          scope="CONDITIONAL"),
    Probe("question_punctuation", "维修店说要七百元？", scope="QUESTION"),
    Probe("question_particle", "维修店说要七百元吗。", scope="QUESTION"),
    Probe("question_tag", "维修店说要七百元，对吗？", scope="QUESTION"),
    Probe("independent_question", "维修店说要七百元，预算是多少？", REPAIR),
    Probe("unrelated_conditional", "维修店说要七百元，如果下雨我就不买。", REPAIR),
    Probe("uncertain_report", "维修店说可能要七百元。", scope="UNCERTAIN"),
    Probe("postposed_uncertainty", "维修店说要七百元，不过我不能确认。", scope="UNCERTAIN"),
    Probe("uncertainty_after_document", "维修店说要七百元，但没有书面报价，仍未核实。", scope="UNCERTAIN",
          evidence="NO_WRITTEN_QUOTE_REPORTED"),
    Probe("secondhand_report", "朋友说；维修店说要七百元。", scope="UNCERTAIN"),
    Probe("user_confirmation_not_vendor_report", "我确认维修费用七百元。", value=None),
    Probe("generic_store_clerk", "店员说要七百元。", value=None),
    Probe("quoted_example", "「维修店说要七百元。」", value=None),
    Probe("unverified_author", "好像要七百元。", value=None),
    Probe("mismatched_duration", "维修店说要七百分钟。", value=None),
    Probe("interval", "维修店说要七百到八百元。", value=None),
    Probe("ambiguous_number", "维修店说要七八百元。", value=None),
    Probe("signed_number", "维修店说要负七百元。", value=None),
    Probe("ambiguous_decimal", "维修店说要一百二点五元。", value=None),
)


def snapshot(view):
    return [[item[key] for key in ("field", "subject", "value", "unit", "status")]
            for item in view["claims"]]


def latest(view):
    return view["semantic"]["turns"][-1]


def bind_identity(item):
    if item is None:
        return None
    return [item["anchor"]["source"], item["source_revision"]]


def observe(case, previous_text, before, after):
    current = latest(after)
    quotes = current.get("vendor_quote_candidates", [])
    if case.value is None:
        assert not quotes, case.name
        return {"case": case.name, "expected": None, "quote": None, "literal": None,
                "nearest": None, "scoped": None, "claims": snapshot(after)}
    [quote] = quotes
    assert quote["authority"] == "NONE" and quote["source_revision"] == after["revision"], case.name
    assert (quote["amount"]["value"], quote["amount"]["currency"], quote["scope"], quote["evidence"]) == (
        case.value, case.currency, case.scope, case.evidence,
    ), case.name
    expected = [case.target, after["revision"] if case.origin == "EXPLICIT" else latest(before)["raw_turn"]["revision"]
                ] if case.target else None
    assert (quote["target"]["origin"] if quote["target"] else None) == (case.origin if expected else None), case.name
    scoped = bind_identity(quote["target"])
    assert scoped == expected, case.name
    direct = scoped if case.origin == "EXPLICIT" else None
    mentions = repair_mentions(previous_text, latest(before)["raw_turn"])
    return {"case": case.name, "expected": expected, "quote": quote, "literal": direct,
            "nearest": direct or (bind_identity(mentions[-1]) if mentions else None), "scoped": scoped,
            "claims": snapshot(after)}


def score(rows, mode):
    return {"matched": sum(row["expected"] is not None and row[mode] == row["expected"] for row in rows),
            "missed": [row["case"] for row in rows if row["expected"] is not None and row[mode] is None],
            "wrong_target": [row["case"] for row in rows if row["expected"] is not None and row[mode] is not None
                             and row[mode] != row["expected"]],
            "false_binding": [row["case"] for row in rows if row["expected"] is None and row[mode] is not None]}


def public_s12(path):
    data = json.loads(path.read_text())
    [prior] = [turn["text"] for turn in data["turns"] if turn["id"] == "S12.1"]
    [report] = [turn["text"] for turn in data["turns"] if turn["id"] == "S12.2"]
    assert (prior, report) == (PRIOR, REPORT)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--public", type=Path, default=ROOT / "reports/v07/PUBLIC_DEVELOPMENT.json")
    args = parser.parse_args()
    public_s12(args.public)
    with TemporaryDirectory() as directory:
        hub = create_conversation_root(Path(directory) / "research", candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)
        rows = []
        for case in CASES:
            before = call(hub, "start", question=case.prior)
            if case.intervening:
                before = call(hub, "turn", before, text=case.intervening)
            after = call(hub, "turn", before, text=case.report)
            row = observe(case, case.intervening or case.prior, before, after)
            ack = call(hub, "turn", after, text="对。")
            row["after_short_ack"] = snapshot(ack)
            if row["quote"]:
                assert all(item[0] in {"cost_max"} for item in row["after_short_ack"]), case.name
            call(hub, "end", ack)
            rows.append(row)
    print(json.dumps({"model_sha256": DIGEST, "cases": rows,
                      "summary": {arm: score(rows, arm) for arm in ("literal", "nearest", "scoped")}},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
