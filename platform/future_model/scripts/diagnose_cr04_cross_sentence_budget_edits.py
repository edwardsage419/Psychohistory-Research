"""Compare explicit cross-sentence target cues against a frozen budget edit host."""
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from psychohistory.decision_continuity import _ADJACENT_OLD_BUDGET, _historical_budget_clause, _YUAN_AMOUNT
from psychohistory.decision_language import _COUNT, _QUOTES, _SENTENCE_ENDS, _parts, _qualified_number

from diagnose_cr04_adjacent_budget_edits import MONEY, SELF_SPEAKERS, Probe, replay
from diagnose_cr04_revisions import DIGEST, ROOT, create_conversation_root


CONTROLS = (
    Probe("explicit_report", "预算上限改为450元。这是小林说的。", None),
    Probe("explicit_advice", "预算上限改为450元。这只是小林的建议。", None),
    Probe("role_report", "预算上限改为450元。这是中介转述的。", None),
    Probe("self_report", "预算上限改为450元。这是我说的。"),
    Probe("independent_speaker", "预算上限改为450元。小林说要签合同。"),
    Probe("intervening_subject", "预算上限改为450元。合同必须签字。这是小林说的。"),
    Probe("quoted_example", '预算上限改为450元。“这是小林说的。”是例句。'),
    Probe("semicolon_report", "预算上限改为450元；这是小林说的。", None),
    Probe("mismatched_explicit_continuation", "之前预算是500元。这次预算上限改为450元。", None),
    Probe("matching_explicit_continuation", "之前预算是600元。这次预算上限改为450元。"),
    Probe("matching_elliptic_continuation", "预算上限原来是600元。改为450元。"),
    Probe("mismatched_elliptic_continuation", "预算上限原来是500元。改为450元。", None),
    Probe("ambiguous_separate_budget", "之前预算是500元。预算上限改为450元。", None),
    Probe("explicitly_independent_budget", "之前预算是500元。另说一件事，预算上限改为450元。"),
    Probe("trial_estimate", "预算试算500元。预算上限改为450元。"),
    Probe("foreign_old_amount", "之前预算是600美元。这次预算上限改为450元。", None),
    Probe("conflicting_old_amounts", "之前预算是500元。之前预算是600元。这次预算上限改为450元。", None),
    Probe("postposed_condition", "预算上限改为450元。前提是可以退款。", None),
)
TRANSFER = (
    Probe("newline_report", "预算上限改为450元\n这是小林说的。", None),
    Probe("explicit_budget_report", "预算上限改为450元。这条预算更正是小林转述的。", None),
    Probe("quoted_old_note", '我记下“之前预算是500元”。预算上限改为450元。'),
    Probe("chinese_old_amount", "原先预算是六百块钱。这次预算上限改为450元。"),
    Probe("later_clause_report", "预算上限改为450元。这是小林说的，合同还没签。", None),
    Probe("phase_old_amount", "试验阶段预算原来是600元。这次预算上限改为450元。", None),
)
BOUNDARY_CASES = (
    Probe("explicit_indirect_ownership", "预算上限改为450元。这个改动来自小林的转述。", None),
    Probe("quoted_continuation", '预算上限改为450元。“这是小林说的”，只用来举例。'),
    Probe("independent_topic_in_second_sentence", "之前预算是500元。另记一件事，预算上限改为450元。"),
)

REPORT = re.compile(
    r"(?:(?:这是|这话是|这条(?:预算更正)?是)\s*(?P<speaker>[\u4e00-\u9fff]{1,8}?)\s*(?:说|称|转述)的"
    r"|(?:这只是|这是)\s*(?P<advisor>[\u4e00-\u9fff]{1,8}?)\s*的建议)"
)
NEARBY_REPORT = re.compile(r"(?:小林|中介)\s*(?:说|称|转述|的建议)")
BOUNDARY = re.compile(r"[ \t\r]*(?:[。；;]|\n)[ \t\r]*")
CONTINUATION_HEAD = re.compile(r"(?:这次|那条|上条)\s*(?:总)?预算(?:上限)?")
NEW_AMOUNT = re.compile(_YUAN_AMOUNT, re.IGNORECASE)
POLICIES = ("nearby", "explicit", "qualified", "qualified_clauses")


def old_value(source):
    match = _ADJACENT_OLD_BUDGET.fullmatch(source)
    amount = re.search(_COUNT, match["amount"]) if match else None
    return _qualified_number(amount[0]) if amount else None


def historical_reference(source, *, quote_aware):
    if quote_aware:
        first_quote = next((index for index, char in enumerate(source) if char in _QUOTES or char == '"'), len(source))
        source = source[:first_quote]
    return _historical_budget_clause(source)


def target_for_policy(row, policy):
    text = row["text"]
    target = row["edit_anchor"]["target"]
    start, end = target["span"]["start"], target["span"]["end"]
    frame = next((item for item in row["frames"] if item["span"] == target["span"]), None)
    if not frame or frame["actor"] or frame["guard"] or frame["epistemic"] != "ASSERTED":
        return None, "SCOPED_EDIT"
    sentences = list(_parts(text, _SENTENCE_ENDS))
    index = next(index for index, (sentence, offset) in enumerate(sentences) if offset <= start < offset + len(sentence))
    current, current_start = sentences[index]
    preceding, before = sentences[index - 1] if index else ("", 0)
    following, after = sentences[index + 1] if index + 1 < len(sentences) else ("", len(text))
    current_end = current_start + len(current)
    if policy == "nearby":
        if NEARBY_REPORT.search(following):
            return None, "NEARBY_SPEAKER"
        if "预算" in preceding and (money := MONEY.search(preceding)):
            value = _qualified_number(money["value"])
            return ("600", "NEARBY_AMOUNT") if value == "600" else (None, "OTHER_NEARBY_AMOUNT")
        return ("600", "SOLE_ACTIVE_BUDGET") if frame["concept"] == "cost" else (None, "NO_TARGET")

    quote_aware = policy == "qualified_clauses"
    report_source, _ = next(iter(_parts(following, ",，")), ("", 0)) if quote_aware else (following, 0)
    if (end == current_end and report_source and BOUNDARY.fullmatch(text[current_end:after]) and
            (report := REPORT.fullmatch(report_source)) and (report["speaker"] or report["advisor"]) not in SELF_SPEAKERS):
        return None, "EXPLICIT_POSTPOSED_ATTRIBUTION"
    if (index and start == current_start and BOUNDARY.fullmatch(text[before + len(preceding):current_start]) and
            historical_reference(preceding, quote_aware=quote_aware)):
        marker = row["edit_anchor"]["marker"]["span"]
        head = text[start:marker["start"]].strip()
        tail = text[marker["end"]:end].strip()
        if (head and not CONTINUATION_HEAD.fullmatch(head)) or not NEW_AMOUNT.fullmatch(tail):
            return None, "UNRESOLVED_BOUNDARY_REFERENCE"
        value = old_value(preceding)
        if policy in {"qualified", "qualified_clauses"}:
            prior = next((item for item in row["frames"] if
                          item["span"] == {"start": before, "end": before + len(preceding)}), None)
            if not prior or prior["scope"] != "previous" or prior["actor"] or prior["guard"] or (
                prior["ambiguous_subject"] or frame["ambiguous_subject"] or prior["subject"] != frame["subject"]
            ):
                return None, "UNRESOLVED_HISTORICAL_SCOPE"
            for older, _ in reversed(sentences[:index-1]):
                if not historical_reference(older, quote_aware=quote_aware):
                    break
                if value is None or old_value(older) != value:
                    return None, "CONFLICTING_OLD_VALUES"
        return ("600", "EXACT_OLD_AMOUNT") if value == "600" else (None, "UNMATCHED_OLD_AMOUNT")
    return ("600", "SOLE_ACTIVE_BUDGET") if frame["concept"] == "cost" else (None, "NO_TARGET")


def summarize(rows):
    metrics = {}
    for name in ("installed", *POLICIES):
        selected = {key: row["installed_target"] if name == "installed" else row["cross_sentence"][name][0]
                    for key, row in rows.items()}
        metrics[name] = {
            "wrong_target": [key for key, value in selected.items() if value is not None and value != rows[key]["expected_target"]],
            "missing_target": [key for key, value in selected.items() if value is None and rows[key]["expected_target"]],
        }
    return metrics


def main():
    with TemporaryDirectory() as root:
        hub = create_conversation_root(Path(root), candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)
        rows = {probe.label: replay(hub, probe, include_frames=True, primary_marker="改为")
                for probe in (*CONTROLS, *TRANSFER, *BOUNDARY_CASES)}
    for row in rows.values():
        row["cross_sentence"] = {policy: target_for_policy(row, policy) for policy in POLICIES}
    metrics = {"controls": summarize({probe.label: rows[probe.label] for probe in CONTROLS}),
               "transfer": summarize({probe.label: rows[probe.label] for probe in TRANSFER}),
               "boundary": summarize({probe.label: rows[probe.label] for probe in BOUNDARY_CASES})}
    print(json.dumps({"metrics": metrics, "outcomes": rows}, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
