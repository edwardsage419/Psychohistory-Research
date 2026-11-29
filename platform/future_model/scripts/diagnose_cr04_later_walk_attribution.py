"""Compare source identity for later-turn attribution of pending walk-limit edits."""

from dataclasses import dataclass
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import DIGEST, ROOT, call, confirmed_control, create_conversation_root
from diagnose_cr04_route_hold_ambiguity import GENERIC, confirm_originals
from diagnose_cr04_unnamed_route_revision import BARE, EDIT, STATION, named_control
from psychohistory.decision_cognition import _INDEPENDENT_CONTINUATION
from psychohistory.decision_language import _COUNT, _SENTENCE_ENDS, _parts, _qualified_number
from psychohistory.decision_route_scope import _NUMBERED_REPORT, _POSTPOSED_REPORT, _SELF_SPEAKERS, _source_matches
from psychohistory.decision_semantics import source_anchor


REPORT = "这是朋友转述的。"
NAMED = "这条步行上限更正是朋友说的。"
NUMERIC = "十二分钟是同事的建议。"
BUDGET = "预算最多400元。"
WAIT = "等待时间最多十二分钟。"
NEWER = "步行上限改为十分钟。"
FRACTIONAL = "步行上限改为12.5分钟"
REPEATED = "步行上限调整为十二分钟"
NAMED_AMOUNT = re.compile(
    rf"(?:这条|那条)?(?P<number>{_COUNT})\s*分钟(?:的)?步行上限更正是\s*"
    r"(?P<speaker>[^，,。！？!?；;\r\n]{1,12}?)\s*(?P<cue>说|称|转述|表示)的"
)


@dataclass(frozen=True)
class Probe:
    name: str
    updates: tuple[str, ...]
    report: str
    expected: str | None = None
    before: str = GENERIC
    mode: str = "generic"
    question: bool = False
    target_update: int = 0
    target_source: str = BARE


CASES = (
    Probe("adjacent_generic", (BARE + "。",), REPORT, "12"),
    Probe("adjacent_other_conditions_retained", (EDIT,), REPORT, "12"),
    Probe("adjacent_explicit_named", (EDIT,), NAMED, "12"),
    Probe("adjacent_exact_minutes", (EDIT,), NUMERIC, "12"),
    Probe("adjacent_arabic_minutes", (EDIT,), "12分钟是同事的说法。", "12"),
    Probe("adjacent_fractional_minutes", (FRACTIONAL + "。",), "12.5分钟是同事的建议。", "12.5",
          target_source=FRACTIONAL),
    Probe("adjacent_spelled_fractional_minutes", (FRACTIONAL + "。",), "十二点五分钟是同事的建议。", "12.5",
          target_source=FRACTIONAL),
    Probe("adjacent_explicit_named_amount", (EDIT,), "这条十二分钟的步行上限更正是同事说的。", "12"),
    Probe("self_relay", (EDIT,), "这是我转述的。", "12"),
    Probe("attribution_question", (EDIT,), "这是朋友说的？", "12", question=True),
    Probe("ascii_named_actor", (EDIT,), "这是Alice说的。", "12"),
    Probe("no_original_unbound_draft", (EDIT,), REPORT, "12", before="先比较两台烤箱。", mode=""),
    Probe("budget_before_edit_same_turn", (BUDGET + EDIT,), REPORT, "12"),
    Probe("budget_after_edit_named_reference", (EDIT + BUDGET,), NAMED, "12"),
    Probe("report_and_independent_budget", (EDIT,), REPORT + BUDGET, "12"),
    Probe("named_report_after_current_budget", (EDIT,), BUDGET + NAMED, "12"),
    Probe("named_report_after_previous_budget", (EDIT, BUDGET), NAMED, "12"),
    Probe("numbered_report_after_previous_budget", (EDIT, BUDGET), NUMERIC, "12"),
    Probe("qualified_report_after_previous_budget", (EDIT, BUDGET), "那条12分钟的步行上限更正是朋友转述的。", "12"),
    Probe("named_report_of_current_newer_draft", (EDIT, NEWER), NAMED, "10", target_update=1, target_source=NEWER[:-1]),
    Probe("numbered_report_of_current_newer_draft", (EDIT, NEWER), "十分钟是同事的建议。", "10",
          target_update=1, target_source=NEWER[:-1]),
    Probe("explicitly_mentions_obsolete_draft", (EDIT, NEWER), "这条十二分钟的步行上限更正是朋友说的。"),
    Probe("numbered_obsolete_12_with_active_10", (EDIT, NEWER), NUMERIC),
    Probe("wrong_number", (EDIT,), "十一分钟是同事的建议。"),
    Probe("original_instead_of_draft_number", (EDIT,), "二十分钟是同事的建议。"),
    Probe("near_fractional_mismatch", (FRACTIONAL + "。",), "12分钟是同事的建议。"),
    Probe("fractional_edit_without_projectable_draft", ("步行上限改为十二点五分钟。",), "12.5分钟是同事的建议。"),
    Probe("self_authored", (EDIT,), "这是我说的。"),
    Probe("numeric_self_authored", (EDIT,), "十二分钟是我本人的建议。"),
    Probe("quoted_report", (EDIT,), "『这是朋友转述的。』"),
    Probe("unrelated_reporting_sentence", (EDIT,), "朋友说要带公章。"),
    Probe("conditioned_report_clause", (EDIT,), "如果下雨，这条步行上限更正是朋友说的。"),
    Probe("report_belongs_to_current_budget", (EDIT,), BUDGET + REPORT),
    Probe("unnamed_report_after_previous_budget", (EDIT, BUDGET), REPORT),
    Probe("previous_budget_is_last_material_clause", (EDIT + BUDGET,), REPORT),
    Probe("numbered_report_competes_with_wait", (EDIT + WAIT,), NUMERIC),
    Probe("numbered_report_competes_with_previous_wait", (EDIT, WAIT), NUMERIC),
    Probe("numbered_report_competes_with_current_wait", (EDIT,), WAIT + NUMERIC),
    Probe("named_report_disambiguates_wait", (EDIT, WAIT), NAMED, "12"),
    Probe("named_across_two_independent_turns", (EDIT, BUDGET, "合同还需要盖章。"), NAMED),
    Probe("already_confirmed_revision", (EDIT, "对。"), REPORT),
    Probe("dismissed_revision", (EDIT, "略过当前草案"), NAMED),
    Probe("withdrawn_original", (EDIT, "撤回原步行上限"), NAMED),
    Probe("no_candidate_after_condition", ("如果下雨\n" + EDIT,), REPORT),
    Probe("named_route_candidate_only", ("车站的步行上限改为十二分钟。",), NAMED, before=STATION, mode="route"),
    Probe("new_edit_in_report_turn", (EDIT,), NEWER + NAMED),
    Probe("two_conflicting_attributions", (EDIT,), REPORT + "这是同事说的。"),
    Probe("same_value_older_distinct_edit", (EDIT, NEWER, REPEATED + "。"), NAMED, "12",
          target_update=2, target_source=REPEATED),
)


def parse_reports(text, digest):
    reports = []
    for sentence, offset in _parts(text, _SENTENCE_ENDS, protect_groups=True):
        numeric = _NUMBERED_REPORT.fullmatch(sentence)
        named = NAMED_AMOUNT.fullmatch(sentence)
        plain = _POSTPOSED_REPORT.fullmatch(sentence)
        match = numeric or named or plain
        if not match or match["speaker"].strip() in _SELF_SPEAKERS and not (
            (named or plain) and match["cue"] == "转述"
        ):
            continue
        kind = "NAMED_NUMBER" if named else "NUMBER" if numeric else "NAMED" if "步行上限更正" in sentence else "PRONOUN"
        value = _qualified_number(match["number"]) if numeric or named else None
        if (numeric or named) and value is None:
            continue
        marker = text[offset + len(sentence):].lstrip(" \t\r")[:1]
        reports.append({"anchor": source_anchor(sentence, offset, digest), "kind": kind, "value": value,
                        "question": marker in {"？", "?"}})
    return reports


def visible_drafts(before, after):
    active = {claim["id"] for claim in after["claims"] if claim["status"] == "PROVISIONAL"}
    return [c for c in before["claims"] if c["field"] == "duration_walk_max" and c["kind"] == "revision"
            and c["status"] == "PROVISIONAL" and c["unit"] == "minute" and not c["subject"] and c["id"] in active]


def last_material_target(text, target):
    parts = [(clause, offset + pos) for sentence, offset in _parts(text, _SENTENCE_ENDS, protect_groups=True)
             for clause, pos in _parts(sentence, "，,", protect_groups=True)
             if not _INDEPENDENT_CONTINUATION.fullmatch(clause)]
    return bool(parts and parts[-1] == (target["source"], target["span"]["start"]))


def competing_minutes(turn, report, target_revision, target, current_revision):
    revision = turn["raw_turn"]["revision"]
    excluded = {target_revision: target["span"], current_revision: report["anchor"]["span"]}
    for frame in turn["frames"]:
        amount = frame.get("quantity_expression")
        if (amount and amount["kind"] == "scalar" and amount["unit"] == "minute" and amount["lower"] == report["value"]
                and frame["span"] != excluded.get(revision)):
            return True
    return False


def source_bound(before, after, sources, text, reports, drafts, *, allow_delayed):
    if len(reports) != 1:
        return None
    [report] = reports
    current = after["semantic"]["turns"][-1]
    current_raw = current["raw_turn"]
    if not _source_matches(text, report["anchor"], current_raw["raw_sha256"]):
        return None
    if any(edit["operation"] == "replace" and edit["target"]["span"] != report["anchor"]["span"]
           and "步行上限" in edit["target"]["source"] for edit in current["edits"]):
        return None
    turns = before["semantic"]["turns"][-2 if allow_delayed and report["kind"] != "PRONOUN" else -1:]
    candidates = []
    for turn in turns:
        raw = turn["raw_turn"]
        revision = raw["revision"]
        if (raw["session_instance"] != current_raw["session_instance"]
                or raw["authority_generation"] != current_raw["authority_generation"] or revision >= current_raw["revision"]):
            continue
        for draft in drafts:
            if draft["source_revision"] != revision or report["value"] is not None and draft["value"] != report["value"]:
                continue
            choices = [item for item in turn["edits"] if item["operation"] == "replace"
                       and item["target"]["source"] == draft["source"] and "步行上限" in item["target"]["source"]]
            if len(choices) != 1:
                continue
            [edit] = choices
            target = edit["target"]
            if not _source_matches(sources[revision], target, raw["raw_sha256"]):
                continue
            if report["kind"] == "PRONOUN" and (revision != before["revision"] or report["anchor"]["span"]["start"] != 0
                                                 or not last_material_target(sources[revision], target)):
                continue
            if report["kind"] == "NUMBER" and any(
                competing_minutes(other, report, revision, target, current_raw["revision"])
                for other in (*turns, current)
            ):
                continue
            candidates.append((draft, edit))
    if len(candidates) != 1:
        return None
    [(draft, edit)] = candidates
    binding = (draft.get("metadata") or {}).get("revision_binding")
    prior_id = binding["prior_claim_id"] if binding else None
    return {"report": report["anchor"], "target": edit["target"], "target_revision": draft["source_revision"],
            "draft_id": draft["id"], "draft_value": draft["value"], "evidence_id": prior_id,
            "linked_edit_challenge_id": prior_id if prior_id and prior_id in edit.get("challenged_claim_ids", ()) else None,
            "source_revision": current_raw["revision"], "disposition": "REVIEW" if report["question"] else "RETIRE",
            "authority": "NONE"}


def walk_claims(view):
    return [[item["value"], item["status"]] for item in view["claims"] if item["field"] == "duration_walk_max"]


def apply_update(hub, view, text):
    if text == "略过当前草案":
        [draft] = visible_drafts(view, view)
        return call(hub, "confirm", view, dismiss_claim_ids=[draft["id"]])
    if text == "撤回原步行上限":
        [original] = [claim for claim in view["claims"] if claim["field"] == "duration_walk_max" and claim["confirmed_at"]]
        return call(hub, "withdraw_evidence", view, claim_ids=[original["id"]], confirmed=True)
    return call(hub, "turn", view, text=text)


def selection_args(draft):
    binding = (draft.get("metadata") or {}).get("revision_binding")
    prior = binding["prior_claim_id"] if binding else draft["prior_ids"][0] if len(draft["prior_ids"]) == 1 else None
    return ({"corrections": [{"claim_id": draft["id"], "supersedes": prior}]}
            if prior else {"claim_ids": [draft["id"]]})


def probe_selection(hub, after, drafts):
    ack = call(hub, "turn", after, text="对。")
    result = {"after_short_ack": walk_claims(ack), "admitted_by_short_ack": [], "stale_rejected": []}
    for draft in drafts:
        [observed] = [c for c in ack["claims"] if c["id"] == draft["id"]]
        if observed["status"] == "USER_CONFIRMED":
            result["admitted_by_short_ack"].append(draft["value"])
        try:
            call(hub, "confirm", after, **selection_args(draft))
        except ValueError as exc:
            assert "此会话已更新" in str(exc)
            result["stale_rejected"].append(draft["value"])
        else:
            raise AssertionError("Stale walk draft could still be selected")
    call(hub, "end", ack)
    return result


def prepare_report(hub, case):
    before = confirm_originals(hub, call(hub, "start", question=case.before), case.mode)
    sources = {1: case.before}
    expected = None
    for index, text in enumerate(case.updates):
        count = len(before["semantic"]["turns"])
        before = apply_update(hub, before, text)
        if len(before["semantic"]["turns"]) != count:
            raw = before["semantic"]["turns"][-1]["raw_turn"]
            sources[raw["revision"]] = text
            if case.expected is not None and index == case.target_update:
                [draft] = [item for item in before["claims"] if item["kind"] == "revision"
                           and item["source_revision"] == raw["revision"] and item["source"] == case.target_source
                           and item["value"] == case.expected and item["status"] == "PROVISIONAL"]
                expected = draft_identity(draft, "REVIEW" if case.question else "RETIRE")
    return before, call(hub, "turn", before, text=case.report), sources, expected


def probe_explicit_selection(hub, case, identities):
    before, after, _, _ = prepare_report(hub, case)
    drafts = visible_drafts(before, after)
    assert [draft_identity(draft, None) for draft in drafts] == identities
    admitted = []
    for draft in drafts:
        after = call(hub, "confirm", after, **selection_args(draft))
        assert any(c["id"] == draft["id"] and c["status"] == "USER_CONFIRMED" for c in after["claims"])
        admitted.append(draft["value"])
    call(hub, "end", after)
    return admitted


def replay(hub, case):
    before, after, sources, expected = prepare_report(hub, case)
    reports = parse_reports(case.report, after["semantic"]["turns"][-1]["raw_turn"]["raw_sha256"])
    drafts = visible_drafts(before, after)
    generic = draft_identity(max(drafts, key=lambda item: item["source_revision"]),
                             "REVIEW" if reports[0]["question"] else "RETIRE") if reports and drafts else None
    nearby = source_bound(before, after, sources, case.report, reports, drafts, allow_delayed=False)
    scoped = source_bound(before, after, sources, case.report, reports, drafts, allow_delayed=True)
    selection = probe_selection(hub, after, drafts)
    identities = [draft_identity(draft, None) for draft in drafts]
    selection["admitted_by_explicit_selection"] = probe_explicit_selection(hub, case, identities) if identities else []
    return {"name": case.name, "expected": expected, "eligible": [item["value"] for item in drafts],
            "frozen_runtime": None, "most_recent_draft": generic, "adjacent_source": receipt_identity(nearby),
            "scoped_source": receipt_identity(scoped), "receipt": scoped,
            "claims_before_report": walk_claims(before), "claims_after_report": walk_claims(after),
            "budget_after_report": [[item["value"], item["status"]] for item in after["claims"] if item["field"] == "cost_max"],
            "selection": selection}


def draft_identity(draft, disposition):
    return [draft["id"], draft["source_revision"], draft["source"], draft["value"], disposition]


def receipt_identity(receipt):
    if receipt is None:
        return None
    return [receipt["draft_id"], receipt["target_revision"], receipt["target"]["source"], receipt["draft_value"],
            receipt["disposition"]]


def score(rows, method):
    return {
        "matched": sum(row["expected"] is not None and row[method] == row["expected"] for row in rows),
        "missed": [row["name"] for row in rows if row["expected"] is not None and row[method] is None],
        "wrong_target": [row["name"] for row in rows if row["expected"] is not None and row[method] is not None
                         and row[method] != row["expected"]],
        "false_retirement": [row["name"] for row in rows if row["expected"] is None and row[method] is not None],
    }


def main():
    with TemporaryDirectory() as directory:
        hub = create_conversation_root(Path(directory) / "research", candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)
        rows = [replay(hub, case) for case in CASES]
        named, generic = named_control(hub), confirmed_control(hub)
    methods = ("frozen_runtime", "most_recent_draft", "adjacent_source", "scoped_source")
    print(json.dumps({"model_sha256": DIGEST, "cases": rows, "score": {name: score(rows, name) for name in methods},
                      "named_control": named, "generic_control": generic}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
