"""Compare historical identity rules on author examples and public revision S08."""

import argparse
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from diagnose_cr04_revisions import DIGEST, ROOT, call, create_conversation_root


PRIOR = "上个月选择了骑车上班，实际有三天迟到。坐公交会怎样我不知道。"
CHANGE = "记录更正一下，实际是两天迟到。"
BICYCLE = "骑车上班"
BUS = "坐公交上班"
TWO = PRIOR + "上个月选择了坐公交上班，实际有三天迟到。"
FROZEN_DATE = date(2026, 11, 29)


@dataclass(frozen=True)
class Probe:
    name: str
    report: str = CHANGE
    outcome: str | None = "PRIOR_SCOPE_REVIEW"
    prior: str = PRIOR
    expected_mode: str | None = None
    expected_month: str = "previous"
    expected_observation: str = "实际有三天迟到"
    count: str = "2"
    intervening: str | None = None


CASES = (
    Probe("public_s08", expected_mode=BICYCLE),
    Probe("explicit_identity", "纠正上个月骑车上班的实际记录，有两天迟到。", "EXACT_SCOPE_REVISION", expected_mode=BICYCLE),
    Probe("explicit_identity_after_separate_notice", "记录更正一下，上个月骑车上班，实际有两天迟到。",
          "EXACT_SCOPE_REVISION", expected_mode=BICYCLE),
    Probe("explicit_travel_alias", "纠正上月骑自行车上班的记录，有两天迟到。", "EXACT_SCOPE_REVISION", expected_mode=BICYCLE),
    Probe("explicit_other_selected_mode", "更正上个月乘公交上班的记录，有两天迟到。", "EXACT_SCOPE_REVISION",
          prior=TWO, expected_mode=BUS),
    Probe("explicit_between_repeated_amounts", "纠正上个月骑车上班的记录，有两天迟到。", "EXACT_SCOPE_REVISION",
          prior=TWO, expected_mode=BICYCLE),
    Probe("absolute_month", "更正2024年2月骑车上班的记录，实际有两天迟到。", "EXACT_SCOPE_REVISION",
          prior="2024年二月选择了骑车上班，实际有三天迟到。", expected_mode=BICYCLE, expected_month="2024-02"),
    Probe("leap_month_29", "记录更正一下，实际有二十九天迟到。", prior="2024年二月骑车上班，实际有三天迟到。",
          expected_mode=BICYCLE, expected_month="2024-02", count="29"),
    Probe("absolute_fullwidth_year", "更正２０２３年十月骑车上班的记录，迟到天数为两天。", "EXACT_SCOPE_REVISION",
          prior="2023年10月骑车上班，实际有三天迟到。", expected_mode=BICYCLE, expected_month="2023-10"),
    Probe("zero_day_count", "记录更正一下，实际有零天迟到。", expected_mode=BICYCLE, count="0"),
    Probe("independent_following_hypothesis", CHANGE + "如果坐公交就少一天。", expected_mode=BICYCLE),
    Probe("independent_following_clause", "记录更正一下，实际是两天迟到，如果坐公交就少一天。", expected_mode=BICYCLE),
    Probe("counterfactual_after_real_observation", prior="上个月骑车上班，实际有三天迟到，如果坐公交就少一天。",
          expected_mode=BICYCLE),
    Probe("independent_budget", CHANGE + "预算最多八百元。", expected_mode=BICYCLE),
    Probe("unsupported_intervening_turn", outcome="NO_EXACT_PRIOR", intervening="预算最多八百元。"),
    Probe("same_amount_multiple_modes", outcome="AMBIGUOUS_PRIOR", prior=TWO),
    Probe("same_amount_multiple_months", outcome="AMBIGUOUS_PRIOR",
          prior=PRIOR + "2024年2月曾骑车上班，实际有三天迟到。2024年3月骑车上班，实际有三天迟到。"),
    Probe("multiple_observations_same_identity", outcome="AMBIGUOUS_PRIOR",
          prior=PRIOR + "上个月选择了骑车上班，实际有四天迟到。"),
    Probe("identical_repeated_sources", outcome="AMBIGUOUS_PRIOR", prior=PRIOR + PRIOR),
    Probe("explicit_same_identity_multiple_sources", "纠正上个月骑车上班的记录，有两天迟到。", "AMBIGUOUS_PRIOR",
          prior=PRIOR + "上个月选择了骑车上班，实际有四天迟到。"),
    Probe("explicit_wrong_mode", "纠正上个月坐公交上班的记录，有两天迟到。", "NO_EXACT_PRIOR"),
    Probe("explicit_wrong_mode_after_separate_notice", "记录更正一下，上个月坐公交上班，实际是两天迟到。", "NO_EXACT_PRIOR"),
    Probe("explicit_wrong_month", "纠正2020年1月骑车上班的记录，有两天迟到。", "NO_EXACT_PRIOR"),
    Probe("different_selected_mode_in_current", "选择了坐公交上班。" + CHANGE, "CONFLICTING_CURRENT_SCOPE"),
    Probe("different_month_in_current", "2024年二月选择了骑车上班。" + CHANGE, "CONFLICTING_CURRENT_SCOPE"),
    Probe("invalid_month", "纠正2026年十三月骑车上班的记录，有两天迟到。", "INVALID_PERIOD"),
    Probe("spelled_decimal_month", "更正2026年十点零月骑车上班的记录，有两天迟到。", "INVALID_PERIOD"),
    Probe("decimal_month", "更正2026年10.0月骑车上班的记录，有两天迟到。", "INVALID_PERIOD"),
    Probe("future_month", "纠正9999年1月骑车上班的记录，有两天迟到。", "INVALID_PERIOD"),
    Probe("count_more_than_calendar", "记录更正一下，实际有三十二天迟到。", "INVALID_DAY_COUNT", count="32"),
    Probe("non_leap_february", "记录更正一下，实际有二十九天迟到。", "INVALID_DAY_COUNT",
          prior="2023年二月骑车上班，实际有三天迟到。", count="29"),
    Probe("half_day_is_not_a_day_count", "记录更正一下，实际有半天迟到。", "INVALID_DAY_COUNT", count="0.5"),
    Probe("elapsed_duration", "记录更正一下，实际是迟到两天。", "MEASURE_MISMATCH"),
    Probe("minute_duration", "记录更正一下，实际迟到两分钟。", "MEASURE_MISMATCH"),
    Probe("total_occurrences", "记录更正一下，实际有两次迟到。", "MEASURE_MISMATCH"),
    Probe("postposed_occurrences", "记录更正一下，实际迟到两次。", "MEASURE_MISMATCH"),
    Probe("only_prior_elapsed_duration", outcome="NO_EXACT_PRIOR", prior="上个月骑车上班，实际是迟到了三天。"),
    Probe("only_prior_occurrences", outcome="NO_EXACT_PRIOR", prior="上个月骑车上班，实际有三次迟到。"),
    Probe("prior_calendar_missing", outcome="NO_EXACT_PRIOR", prior="选择了骑车上班，实际有三天迟到。"),
    Probe("prior_mode_missing", outcome="NO_EXACT_PRIOR", prior="上个月实际有三天迟到。"),
    Probe("prior_hypothesis", outcome="NO_EXACT_PRIOR", prior="如果走这条路，上个月骑车上班，实际有三天迟到。"),
    Probe("prior_hypothesis_suffix", outcome="NO_EXACT_PRIOR", prior="上个月选择了骑车上班，实际有三天迟到，只是假设。"),
    Probe("prior_example_prefix", outcome="NO_EXACT_PRIOR", prior="仅供举例，上个月选择了坐公交上班，实际有一天迟到。"),
    Probe("prior_competing_count_same_sentence", outcome="NO_EXACT_PRIOR",
          prior="上个月选择了骑车上班，实际有三天迟到，实际有四天迟到。"),
    Probe("prior_report", outcome="NO_EXACT_PRIOR", prior="小林说，上个月骑车上班，实际有三天迟到。"),
    Probe("prior_question", outcome="NO_EXACT_PRIOR", prior="上个月骑车上班，实际有三天迟到吗？"),
    Probe("prior_future_observation", outcome="NO_EXACT_PRIOR", prior="9999年1月骑车上班，实际有三天迟到。"),
    Probe("prior_quote", outcome="NO_EXACT_PRIOR", prior="示例「上个月骑车上班，实际有三天迟到」。"),
    Probe("current_report", "朋友说，记录更正一下，实际有两天迟到。", "SOURCE_REVIEW"),
    Probe("current_named_report", "小林说；记录更正一下，实际有两天迟到。", "SOURCE_REVIEW"),
    Probe("current_report_with_context", "小林说他核过签到表，记录更正一下，实际是两天迟到。", "SOURCE_REVIEW"),
    Probe("current_conditional", "如果看签到表，记录更正一下，实际有两天迟到。", "SOURCE_REVIEW"),
    Probe("current_guard_contains_gangcai", "如果刚才核对过了，记录更正一下，实际是两天迟到。", "SOURCE_REVIEW"),
    Probe("current_guard_contains_jiujin", "如果公交站就近有签到表，记录更正一下，实际是两天迟到。", "SOURCE_REVIEW"),
    Probe("current_suffix_guard", "记录更正一下，实际有两天迟到；前提是同事核对。", "SOURCE_REVIEW"),
    Probe("current_punctuation_question", "记录更正一下，实际有两天迟到？", "SOURCE_REVIEW"),
    Probe("current_lexical_question", "记录更正一下，实际有两天迟到吗。", "SOURCE_REVIEW"),
    Probe("current_question_tag", "记录更正一下，实际有两天迟到，对吗？", "SOURCE_REVIEW"),
    Probe("current_relay_suffix", "记录更正一下，实际有两天迟到。这是小林说的。", "SOURCE_REVIEW"),
    Probe("named_correction_relay_suffix", "记录更正一下，实际是两天迟到。这条记录更正是朋友说的。", "SOURCE_REVIEW"),
    Probe("current_hypothesis_suffix", "记录更正一下，实际是两天迟到。这只是估计。", "SOURCE_REVIEW"),
    Probe("current_unverified_suffix", "记录更正一下，实际有两天迟到，但尚未核实。", "SOURCE_REVIEW"),
    Probe("current_quoted_example", "「记录更正一下，实际有两天迟到。」", None),
    Probe("no_edit_notice", "上个月骑车上班，实际有两天迟到。", None),
    Probe("two_conflicting_corrections", CHANGE + "记录更正一下，实际是一天迟到。", None),
    Probe("conflicting_unparsed_correction", CHANGE + "记录更正一下，迟到天数现在还不知道。", None),
    Probe("conflicting_notice_across_sentence_boundary", CHANGE + "记录更正一下。迟到天数还不知道。", None),
    Probe("competing_corrections_same_notice", "记录更正一下，实际是两天迟到，实际是四天迟到。", None),
)


def latest(view):
    return view["semantic"]["turns"][-1]


def snapshot(view):
    return [[item[key] for key in ("field", "subject", "value", "status")] for item in view["claims"]]


def raw_identity(observation):
    if observation is None:
        return None
    return [observation["selected_mode"]["source"], observation["month"], observation["observation"]["source"],
            observation["source_revision"]]


def observe(case, before, after, today):
    prior = latest(before)
    revision = latest(after).get("historical_tardiness_revision")
    assert (revision["outcome"] if revision else None) == case.outcome, case.name
    expected = None
    if case.expected_mode:
        month = case.expected_month
        if month == "previous":
            month = (today.replace(day=1) - timedelta(days=1)).isoformat()[:7]
        expected = [case.expected_mode, month, case.expected_observation, prior["raw_turn"]["revision"]]
    scoped = raw_identity(revision["prior"]) if revision else None
    assert scoped == expected, case.name
    observations = prior.get("historical_tardiness_observations", ())
    literal = None
    if revision:
        assert revision["authority"] == "NONE" and revision["source_revision"] == after["revision"], case.name
        current = revision["current"]
        assert current["value"] == case.count, case.name
        if (current["period"] and current["scope"] == "ASSERTED" and current["measure"] == "LATE_DAYS"
                and current["value"] is not None and Decimal(current["value"]) <= 31):
            candidates = [item for item in observations if (item["month"], item["mode"]) == (current["month"], current["mode"])]
            if len(candidates) == 1:
                literal = raw_identity(candidates[0])
    nearest = raw_identity(observations[-1]) if revision and observations else None
    return {"case": case.name, "expected": expected, "literal": literal, "nearest": nearest,
            "scoped": scoped, "revision": revision, "claims": snapshot(after)}


def score(rows, mode):
    return {"matched": sum(row["expected"] is not None and row[mode] == row["expected"] for row in rows),
            "missed": [row["case"] for row in rows if row["expected"] is not None and row[mode] is None],
            "wrong_target": [row["case"] for row in rows if row["expected"] is not None and row[mode] is not None
                             and row[mode] != row["expected"]],
            "false_binding": [row["case"] for row in rows if row["expected"] is None and row[mode] is not None]}


def public_s08(path):
    turns = json.loads(path.read_text())["turns"]
    assert [turn["text"] for turn in turns if turn["id"] in {"S08.1", "S08.2"}] == [PRIOR, CHANGE]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--public", type=Path, default=ROOT / "reports/v07/PUBLIC_DEVELOPMENT.json")
    args = parser.parse_args()
    public_s08(args.public)
    with TemporaryDirectory() as directory:
        hub = create_conversation_root(Path(directory) / "research", candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)
        rows = []
        with patch.object(hub, "_clock", return_value=datetime(2026, 11, 29, 12, tzinfo=UTC)):
            for case in CASES:
                before = call(hub, "start", question=case.prior)
                if case.intervening:
                    before = call(hub, "turn", before, text=case.intervening)
                after = call(hub, "turn", before, text=case.report)
                row = observe(case, before, after, FROZEN_DATE)
                ack = call(hub, "turn", after, text="对。")
                row["after_short_ack"] = snapshot(ack)
                assert all(item[0] == "cost_max" for item in row["after_short_ack"]), case.name
                call(hub, "end", ack)
                rows.append(row)
    print(json.dumps({"model_sha256": DIGEST, "calendar_date": FROZEN_DATE.isoformat(), "cases": rows,
                      "summary": {arm: score(rows, arm) for arm in ("literal", "nearest", "scoped")}},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
