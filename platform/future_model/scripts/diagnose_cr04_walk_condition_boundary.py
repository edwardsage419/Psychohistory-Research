"""Compare condition continuity for generic and destination walk revisions."""

from dataclasses import dataclass
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import DIGEST, ROOT, call, create_conversation_root
from diagnose_cr04_route_hold_ambiguity import GENERIC, confirm_originals
from diagnose_cr04_unnamed_route_revision import BARE, EDIT, STATION, WEEKEND, named_control
from psychohistory.decision_language import (
    _GUARD_CONTINUATIONS, _GUARD_OPENERS, _SENTENCE_ENDS, _condition_relations, _parts,
)
from psychohistory.decision_route_scope import _source_matches
from psychohistory.decision_semantics import source_anchor


NAMED = "车站的步行上限改为十二分钟"
TIMED = "周末" + NAMED
WEAK_GAP = re.compile(r"[；;\r\n\t ]+")
EXPLICIT_BRANCH_GAP = re.compile(r"[。；;\r\n\t ]+")
BRANCH = re.compile(r"^(否则|那么|则|就|才)")


@dataclass(frozen=True)
class Probe:
    name: str
    text: str
    conditioned: bool
    target: str = BARE
    before: str = GENERIC
    mode: str = "generic"
    obligation: str = ""


CASES = (
    Probe("comma", "如果下雨，" + EDIT, True),
    Probe("newline", "如果下雨\n" + EDIT, True),
    Probe("semicolon", "如果下雨；" + EDIT, True),
    Probe("ascii_semicolon", "如果下雨;" + EDIT, True),
    Probe("crlf", "如果下雨\r\n  " + EDIT, True),
    Probe("blank_line", "如果下雨\n\n" + EDIT, True),
    Probe("weak_separator_sequence", "如果下雨；\n" + EDIT, True),
    Probe("unless", "除非地铁开通；" + EDIT, True),
    Probe("if_only_time", "只有暴雨时\n" + EDIT, True),
    Probe("hypothesis", "假设地铁停运；" + EDIT, True),
    Probe("precondition_header", "前提是地铁开通\n" + EDIT, True),
    Probe("explicit_branch_after_period", "如果下雨。则" + EDIT, True, target="则" + BARE),
    Probe("explicit_branch_after_newline", "如果下雨\n则" + EDIT, True, target="则" + BARE),
    Probe("unless_with_explicit_branch", "除非地铁开通\n才" + EDIT, True, target="才" + BARE),
    Probe("alternative_branch_after_completed_first", "如果下雨，我就带伞；否则" + EDIT, True, target="否则" + BARE),
    Probe("concatenated_guard", "如果下雨\n并且刮风；" + EDIT, True),
    Probe("three_guard_fragments", "如果下雨；并且刮风\n而且地铁停运\n" + EDIT, True),
    Probe("suffix_condition", BARE + "。前提是地铁开通。", True),
    Probe("unbound_original", "如果下雨\n" + EDIT, True, before="先比较两台烤箱。", mode=""),
    Probe("independent_budget", "如果下雨\n" + EDIT + "预算最多400元。", True, obligation="预算最多400元"),
    Probe("independent_wait", "如果下雨；" + EDIT + "等待时间要少于十分钟。", True, obligation="等待时间要少于十分钟"),
    Probe("named_comma", "如果下雨，" + NAMED + "。", True, target=NAMED, before=STATION, mode="route"),
    Probe("named_newline", "如果下雨\n" + NAMED + "。", True, target=NAMED, before=STATION, mode="route"),
    Probe("named_semicolon", "如果下雨；" + NAMED + "。", True, target=NAMED, before=STATION, mode="route"),
    Probe("named_with_independent_budget", "如果下雨\n" + NAMED + "。预算最多400元。", True,
          target=NAMED, before=STATION, mode="route", obligation="预算最多400元"),
    Probe("timed_named_newline", "如果下雨\n" + TIMED + "。", True, target=TIMED, before=WEEKEND, mode="route"),
    Probe("named_suffix", NAMED + "。前提是地铁开通。", True, target=NAMED, before=STATION, mode="route"),
    Probe("bare", EDIT, False),
    Probe("period_ends_header", "如果下雨。" + EDIT, False),
    Probe("question_ends_header", "如果下雨？\n" + EDIT, False),
    Probe("guard_already_completed_inline", "如果下雨我就带伞；" + EDIT, False),
    Probe("guard_already_completed_comma", "如果下雨，我就带伞；" + EDIT, False),
    Probe("explicit_scope_reset", "如果下雨；无论下不下雨。" + EDIT, False),
    Probe("explicit_other_requirement", "如果下雨；另一个决定是要签约。" + EDIT, False),
    Probe("quoted_guard", "「如果下雨」\n" + EDIT, False),
    Probe("ascii_quoted_guard", "'如果下雨'\n" + EDIT, False),
    Probe("completed_reported_guard", "朋友说如果下雨，就带伞。" + EDIT, False),
    Probe("only_quantity_observation", "只有一个空插座\n" + EDIT, False),
    Probe("statement_before_semicolon", "今天下雨；" + EDIT, False),
    Probe("named_without_condition", NAMED + "。", False, target=NAMED, before=STATION, mode="route"),
    Probe("named_after_completed_branch", "如果下雨，我就带伞；" + NAMED + "。", False,
          target=NAMED, before=STATION, mode="route"),
    Probe("titled_new_requirement", "其他条件保留。" + EDIT, False),
)


def prior_guard(text, turn, target):
    """Return a naive hold and an exact conditional link for the same edit."""
    digest = turn["raw_turn"]["raw_sha256"]
    if not _source_matches(text, target, digest):
        return False, None
    start, end = target["span"]["start"], target["span"]["end"]
    sentences = list(_parts(text, _SENTENCE_ENDS, protect_groups=True))
    for relation in turn["relations"]:
        if (relation["kind"] == "condition" and relation["target"]["span"] == target["span"]
                and _source_matches(text, relation["guard"], digest)):
            return True, relation
    index = next((i for i, (sentence, offset) in enumerate(sentences)
                  if any((offset + pos, offset + pos + len(clause)) == (start, end)
                         for clause, pos in _parts(sentence, "，,", protect_groups=True))), None)
    if not index:
        return False, None
    branch = BRANCH.match(target["source"])
    boundary = EXPLICIT_BRANCH_GAP if branch else WEAK_GAP
    previous, pos = sentences[index - 1]
    gap = text[pos + len(previous):sentences[index][1]]
    naive = bool(WEAK_GAP.fullmatch(gap) and any(char in gap for char in "；;\n") and _GUARD_OPENERS.match(previous))
    if not boundary.fullmatch(gap) or not any(char in gap for char in "。；;\n"):
        return naive, None

    head_index = index - 1
    while previous.startswith(_GUARD_CONTINUATIONS) and head_index:
        earlier, earlier_pos = sentences[head_index - 1]
        continuation_gap = text[earlier_pos + len(earlier):pos]
        if not WEAK_GAP.fullmatch(continuation_gap) or not any(char in continuation_gap for char in "；;\n"):
            break
        head_index -= 1
        previous, pos = earlier, earlier_pos
    opening = _GUARD_OPENERS.match(previous)
    if not opening or previous[opening.end():].strip() == "":
        return naive, None
    if opening[0] == "只有" and not previous.endswith(("时", "情况下")) and not (branch and branch[0] == "才"):
        return naive, None
    clauses = list(_parts(previous, "，,", protect_groups=True))
    internal = _condition_relations(previous, pos, clauses, digest)
    polarity = "when_false" if opening[0] == "除非" else "when_true"
    if internal:
        if not branch or branch[0] != "否则" or head_index != index - 1:
            return naive, None
        guard = internal[-1][1]["guard"]
        polarity = "when_false" if polarity == "when_true" else "when_true"
    else:
        if len(clauses) != 1 or branch and branch[0] == "否则":
            return naive, None
        preceding, offset = sentences[index - 1]
        guard = source_anchor(text[pos:offset + len(preceding)], pos, digest)
        if opening[0] == "除非" and branch and branch[0] == "才":
            polarity = "when_true"
    return naive, {"kind": "condition", "guard": guard, "target": target, "polarity": polarity, "authority": "NONE"}


def destination_selection(hub, after, candidate, original):
    if not candidate:
        call(hub, "end", after)
        return {"explicit": None, "stale_rejected": False}
    args = {"candidate_id": candidate["destination"]["id"], "prior_claim_id": original["id"], "confirmed": True}
    checked = call(hub, "confirm_destination_bound", after, **args)
    try:
        call(hub, "confirm_destination_bound", after, **args)
    except ValueError as exc:
        assert "此会话已更新" in str(exc)
    else:
        raise AssertionError("A stale route candidate was accepted")
    result = [[claim["field"], claim["value"], claim["status"]] for claim in checked["claims"]]
    assert result[-1][1:] == ["12", "USER_CONFIRMED"]
    call(hub, "end", checked)
    return {"explicit": result, "stale_rejected": True}


def generic_selection(hub, after, draft):
    ack = call(hub, "turn", after, text="对。")
    result = {"short_ack": None, "explicit": None, "stale_rejected": False}
    if draft:
        [item] = [claim for claim in ack["claims"] if claim["id"] == draft["id"]]
        result["short_ack"] = item["status"]
        priors = draft["prior_ids"]
        assert len(priors) <= 1
        args = ({"corrections": [{"claim_id": draft["id"], "supersedes": priors[0]}]}
                if priors else {"claim_ids": [draft["id"]]})
        try:
            call(hub, "confirm", after, **args)
        except ValueError as exc:
            assert "此会话已更新" in str(exc)
        else:
            raise AssertionError("A stale generic candidate was accepted")
        result["stale_rejected"] = True
        if item["status"] == "PROVISIONAL":
            ack = call(hub, "confirm", ack, **args)
            result["explicit"] = next(claim["status"] for claim in ack["claims"] if claim["id"] == draft["id"])
    call(hub, "end", ack)
    return result


def replay(hub, case):
    view = confirm_originals(hub, call(hub, "start", question=case.before), case.mode)
    after = call(hub, "turn", view, text=case.text)
    turn = after["semantic"]["turns"][-1]
    targets = [edit["target"] for edit in turn["edits"] if edit["target"]["source"] == case.target]
    assert len(targets) <= 1, case.name
    naive, scoped = prior_guard(case.text, turn, targets[0]) if targets else (False, None)
    if scoped:
        assert all(_source_matches(case.text, scoped[key], turn["raw_turn"]["raw_sha256"])
                   for key in ("guard", "target")), case.name
    generic = [claim for claim in after["claims"] if claim["field"] == "duration_walk_max"
               and claim["source"] == case.target and claim["status"] == "PROVISIONAL"]
    named = [item for item in turn.get("destination_edit_candidates", ()) if item["target"]["source"] == case.target]
    assert len(generic) + len(named) <= 1, case.name
    selectable = bool(generic or named)
    held = not selectable
    obligation = None
    if case.obligation:
        items = (*after["semantic"]["blocking_obligations"], *after["claims"])
        obligation = any(item["source"] == case.obligation for item in items)
        assert obligation, case.name
    original_states = [[item["field"], item["value"], item["status"]] for item in after["claims"]
                       if item["source_revision"] < after["revision"]]
    if case.mode == "route":
        [original] = [item for item in view["claims"] if item["kind"] == "route_bound"]
        selection = destination_selection(hub, after, named[0] if named else None, original)
    else:
        selection = generic_selection(hub, after, generic[0] if generic else None)
    return {
        "name": case.name, "conditioned": case.conditioned, "selectable": selectable, "original_states": original_states,
        "draft_kind": "ROUTE" if named else "GENERIC" if generic else None, "condition": scoped,
        "current_hold": held, "previous_prefix_hold": held or naive, "source_bound_hold": held or scoped is not None,
        "independent_obligation": obligation, "selection": selection,
    }


def score(rows, method):
    return {
        "condition_holds": sum(row["conditioned"] and row[method] for row in rows),
        "missed_conditions": [row["name"] for row in rows if row["conditioned"] and not row[method]],
        "independent_kept": sum(not row["conditioned"] and not row[method] for row in rows),
        "false_holds": [row["name"] for row in rows if not row["conditioned"] and row[method]],
    }


def independent_budget_control(hub):
    before = confirm_originals(hub, call(hub, "start", question=GENERIC), "generic")
    after = call(hub, "turn", before, text="如果下雨\n" + EDIT + "预算最多400元。")
    [budget] = [item for item in after["claims"] if item["field"] == "cost_max"]
    checked = call(hub, "confirm", after, claim_ids=[budget["id"]])
    result = [[item["field"], item["value"], item["status"]] for item in checked["claims"]]
    assert ["cost_max", "400", "USER_CONFIRMED"] in result
    assert ["duration_walk_max", "12", "PROVISIONAL"] in result
    call(hub, "end", checked)
    return result


def main():
    with TemporaryDirectory() as directory:
        hub = create_conversation_root(Path(directory) / "research", candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)
        rows = [replay(hub, case) for case in CASES]
        named = named_control(hub)
        budget = independent_budget_control(hub)
    methods = ("current_hold", "previous_prefix_hold", "source_bound_hold")
    print(json.dumps({"model_sha256": DIGEST, "cases": rows, "score": {name: score(rows, name) for name in methods},
                      "named_control": named, "independent_budget_control": budget}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
