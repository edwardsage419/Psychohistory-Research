"""Compare context signals for cross-clause budget edits without changing the host."""
from dataclasses import dataclass
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from psychohistory.decision_language import _COUNT, _SENTENCE_ENDS, _parts, _qualified_number

from diagnose_cr04_alternative_budget_edits import Case, edits, prepare, snapshot
from diagnose_cr04_revisions import DIGEST, ROOT, call, create_conversation_root


@dataclass(frozen=True)
class Probe:
    label: str
    text: str
    target: str | None = "600"


PROBES = (
    Probe("mismatch_prefix", "之前预算是500元，这次预算上限改为450元。", None),
    Probe("mismatch_suffix", "预算上限原来是500元，改为450元。", None),
    Probe("matched_prefix", "之前预算是600元，这次预算上限改为450元。"),
    Probe("matched_suffix", "预算上限原来是600元，改为450元。"),
    Probe("reported_suffix", "预算上限改为450元，这是小林说的。", None),
    Probe("reported_role_suffix", "预算上限改为450元，这是中介说的。", None),
    Probe("self_suffix", "预算上限改为450元，这是我说的。"),
    Probe("new_sentence_speaker", "预算上限改为450元。小林说要签合同。"),
    Probe("independent_report", "预算上限改为450元，另外小林说要签合同。"),
    Probe("independent_estimate", "预算试算500元，预算上限改为450元。"),
    Probe("explicit_scope_reset", "之前预算是500元，另外，预算上限改为450元。"),
    Probe("separate_historical_sentence", "之前预算是500元。另说一件事，预算上限改为450元。"),
    Probe("guarded_old_amount", "如果能退款，之前预算是600元，这次预算上限改为450元。", None),
    Probe("conflicting_old_amounts", "之前预算是500元，之前预算是600元，这次预算上限改为450元。", None),
    Probe("foreign_old_amount", "之前预算是600美元，这次预算上限改为450元。", None),
    Probe("quote_with_interior_comma", '我记录了“之前预算是500元，供讨论”。预算上限改为450元。'),
    Probe("phase_old_amount", "试验阶段预算原来是600元，预算上限改为450元。", None),
    Probe("standalone_edit", "预算上限改为450元。"),
)
TRANSFER = (
    Probe("reported_suggestion", "预算上限改为450元，这只是小林的建议。", None),
    Probe("postposed_guard", "预算上限改为450元，前提是可以退款。", None),
    Probe("reported_prior", "负责人说，之前预算是600元，这次预算上限改为450元。", None),
    Probe("chinese_old_amount", "之前预算是六百块钱，这次预算上限改为450元。"),
    Probe("historical_rewording", "原先预算是600元，这次预算上限改为450元。"),
    Probe("foreign_prefix", "之前预算是美元600，这次预算上限改为450元。", None),
)

MONEY = re.compile(rf"(?P<value>{_COUNT})\s*元")
OLD_HEAD = (
    r"(?:(?:之前|原先|原来|此前|先前)(?:的)?\s*(?:总)?预算(?:上限)?\s*(?:是|为)?"
    r"|(?:总)?预算(?:上限)?\s*(?:之前|原先|原来|此前|原本)\s*(?:是|为)?)"
)
EXACT_OLD = re.compile(rf"{OLD_HEAD}\s*(?P<value>{_COUNT})\s*(?:元|块钱?)")
EDIT_HEAD = re.compile(r"(?:这次\s*)?(?:(?:总)?预算(?:上限)?)?")
REPORT_SUFFIX = re.compile(r"(?:这是|这话是|这条是)\s*(?P<speaker>[\u4e00-\u9fff]{1,8}?)\s*(?:说|称|转述)的")
NEARBY_SPEAKER = re.compile(r"(?:这是)?(?P<speaker>小林|中介)说")
SELF_SPEAKERS = {"我", "本人", "我本人", "我自己"}


def sentence_clauses(text, target):
    offset = target["span"]["start"]
    for sentence, start in _parts(text, _SENTENCE_ENDS):
        if start <= offset < start + len(sentence):
            return [(clause, start + pos) for clause, pos in _parts(sentence, ",，")]
    raise ValueError("Edit target has no sentence")


def decision(case, turn, edit, frame, confirmed, policy):
    if not frame or frame.get("guard") or frame.get("actor") or frame["epistemic"] != "ASSERTED":
        return None, "SCOPED_EDIT"
    target = edit["target"]
    start = target["span"]["start"]
    clauses = (list(_parts(case.text, ",，" + _SENTENCE_ENDS)) if policy == "nearby" else
               sentence_clauses(case.text, target))
    index = next((index for index, (_, offset) in enumerate(clauses) if offset == start), None)
    if index is None:
        return None, "NO_CLAUSE"
    before = clauses[index - 1] if index else ("", -1)
    following = clauses[index + 1] if index + 1 < len(clauses) else ("", -1)
    qualifier = frame.get("qualifier") or {}
    qualifier_start = qualifier.get("span", {}).get("start")
    if policy == "nearby":
        if NEARBY_SPEAKER.search(following[0]):
            return None, "NEARBY_SPEAKER"
        money = MONEY.search(before[0]) if "预算" in before[0] else None
    else:
        report = REPORT_SUFFIX.fullmatch(following[0])
        if report and report["speaker"] not in SELF_SPEAKERS:
            if policy != "qualified" or qualifier_start == following[1]:
                return None, "DEICTIC_REPORT_SUFFIX"
        head = case.text[start:edit["marker"]["span"]["start"]].strip()
        money = EXACT_OLD.fullmatch(before[0]) if EDIT_HEAD.fullmatch(head) else None
        if policy == "qualified" and money:
            prior = next((item for item in turn["frames"] if item["span"]["start"] == before[1]), None)
            if (not prior or prior["scope"] != "previous" or prior.get("guard") or prior.get("actor")
                    or qualifier_start != before[1]):
                return None, "UNRESOLVED_OLD_SCOPE"
            old_mentions = {match["value"] for clause, _ in clauses[:index] if (match := EXACT_OLD.fullmatch(clause))}
            if len({_qualified_number(value) for value in old_mentions}) > 1:
                return None, "MULTIPLE_OLD_VALUES"
        if not money and "预算" in before[0] and any(mark in before[0] for mark in ("原来", "之前", "原先", "此前")):
            return None, "UNSUPPORTED_OLD_VALUE_OR_SCOPE"
    if money:
        value = _qualified_number(money["value"])
        return (value, "EXACT_OLD_VALUE") if value in confirmed else (None, "UNMATCHED_OLD_VALUE")
    return (confirmed[0], "SOLE_ACTIVE_BUDGET") if len(confirmed) == 1 else (None, "NO_UNIQUE_ACTIVE_BUDGET")


def replay(hub, probe, *, include_frames=False, primary_marker=None):
    case = Case(probe.label, probe.text)
    before = prepare(hub, case)
    initial = {item["id"]: item for item in before["claims"]}
    budgets = [value for value in initial.values() if value["field"] == "cost_max" and value["status"] == "USER_CONFIRMED"]
    [budget] = budgets
    proposed = call(hub, "turn", before, text=case.text)
    turn = proposed["semantic"]["turns"][-1]
    [edit] = [item for item in turn["edits"] if primary_marker is None or item["marker"]["source"] == primary_marker]
    frame = next((item for item in turn["frames"] if item["span"] == edit["target"]["span"]), None)
    drafted = [item for item in proposed["claims"] if item["kind"] == "revision" and
               item["value"] == "450" and budget["id"] in item["prior_ids"]]
    after, outcome = proposed, "NO_UNIQUE_DISPLAYED_REVISION"
    if len(drafted) == 1:
        try:
            after = call(hub, "confirm", proposed, corrections=[{"claim_id": drafted[0]["id"], "supersedes": budget["id"]}])
            outcome = "CONFIRMED"
        except ValueError as exc:
            outcome = f"REJECTED: {exc}"
    installed = next((item["supersedes"] for item in snapshot(after, initial)["claims"] if item["supersedes"]), None)
    policies = {policy: decision(case, turn, edit, frame, [budget["value"]], policy)
                for policy in ("nearby", "explicit", "qualified")}
    result = {"text": case.text, "expected_target": probe.target, "installed_target": installed,
              "policies": policies, "qualifier": (frame or {}).get("qualifier"), "edit": edits(proposed, initial),
              "proposed": snapshot(proposed, initial), "after": snapshot(after, initial), "outcome": outcome}
    if include_frames:
        result["edit_anchor"] = {key: edit[key] for key in ("target", "marker")}
        result["frames"] = [{key: item[key] for key in (
            "source", "span", "scope", "concept", "subject", "ambiguous_subject", "actor", "guard", "epistemic",
        )} for item in turn["frames"]]
    call(hub, "end", after)
    return result


def score(rows):
    metrics = {}
    for name in ("installed", "nearby", "explicit", "qualified"):
        matches = {key: row["installed_target"] if name == "installed" else row["policies"][name][0]
                   for key, row in rows.items()}
        metrics[name] = {
            "wrong_target": [key for key, value in matches.items() if value is not None and
                             value != rows[key]["expected_target"]],
            "missing_target": [key for key, value in matches.items() if value is None and rows[key]["expected_target"]],
        }
    return metrics


def main():
    with TemporaryDirectory() as root:
        hub = create_conversation_root(Path(root), candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)
        rows = {probe.label: replay(hub, probe) for probe in (*PROBES, *TRANSFER)}
    results = {"controls": score({probe.label: rows[probe.label] for probe in PROBES}),
               "transfer": score({probe.label: rows[probe.label] for probe in TRANSFER})}
    print(json.dumps({"metrics": results, "outcomes": rows}, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
