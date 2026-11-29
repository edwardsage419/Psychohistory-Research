"""Compare report spans and replay independent material in temporary sessions."""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from diagnose_cr04_alternative_budget_edits import Case, prepare
from diagnose_cr04_later_turn_budget_edits import apply_explicit, claims, last_turn
from diagnose_cr04_named_budget_attribution import (
    BARE, CONTRACT, EDIT_450, EDIT_480, NAMED, WITHDRAWAL, introduced_edits, read_report, resolve,
)
from diagnose_cr04_revisions import DIGEST, ROOT, call, create_conversation_root
from psychohistory.decision_continuity import budget_report
from psychohistory.decision_language import _SENTENCE_ENDS, _parts
from psychohistory.decision_semantics import source_anchor


WALK = "步行时间要少于30分钟"
Q450 = "450元那条预算更正是小林转述的"
REPORT = NAMED[:-1]
DEICTIC = BARE[:-1]
NEW = EDIT_480[:-1]
CONDITION = re.compile(r"^(?:如果|假如|若|只要|要是|除非|一旦|倘若)")
DELIMITERS = re.compile(r"[^。！？!?；;，,\n]+")


@dataclass(frozen=True)
class Probe:
    name: str
    text: str
    old_report: str | None = None
    older: str = ""
    historical_edit: str = EDIT_450
    kept: str = ""
    fresh_draft: bool = False
    shadow: bool = False


CASES = (
    Probe("whole_turn", NAMED, REPORT),
    Probe("leading_bare", f"{DEICTIC}。{WALK}。", DEICTIC, kept=WALK, shadow=True),
    Probe("leading_named", f"{REPORT}。{WALK}。", REPORT, kept=WALK, shadow=True),
    Probe("leading_amount", f"{Q450}。{WALK}。", Q450, kept=WALK, shadow=True),
    Probe("semicolon", f"{REPORT}；{WALK}。", REPORT, kept=WALK, shadow=True),
    Probe("newline", f"{REPORT}\n{WALK}。", REPORT, kept=WALK),
    Probe("reversed_named", f"{WALK}。  {REPORT}。", REPORT, kept=WALK, shadow=True),
    Probe("reversed_bare", f"{WALK}。{DEICTIC}。", kept=WALK),
    Probe("reversed_amount", f"\n🧭。{WALK}。{Q450}。", Q450, kept=WALK, shadow=True),
    Probe("new_after_named", f"{REPORT}。{NEW}。", REPORT, fresh_draft=True, shadow=True),
    Probe("new_after_amount", f"{Q450}。{NEW}。", Q450, fresh_draft=True, shadow=True),
    Probe("new_after_bare", f"{DEICTIC}。{NEW}。", DEICTIC, fresh_draft=True, shadow=True),
    Probe("new_after_named_semicolon", f"{REPORT}；{NEW}。", REPORT, fresh_draft=True),
    Probe("new_before_bare", f"{NEW}。{DEICTIC}。"),
    Probe("new_before_named", f"{NEW}。{REPORT}。"),
    Probe("new_before_distinct_amount", f"{NEW}。{Q450}。", Q450, fresh_draft=True),
    Probe("comma_with_reset", f"{REPORT}，另外{WALK}。", REPORT, kept=f"另外{WALK}"),
    Probe("condition_with_comma", f"如果能退款，{REPORT}。{WALK}。", kept=WALK),
    Probe("incomplete_condition", f"如果能退款；{REPORT}。{WALK}。", kept=WALK),
    Probe("guarded_new_edit", f"{REPORT}。如果能退款，{NEW}。", REPORT, shadow=True),
    Probe("quote", f"「示例。{REPORT}。仅供讨论。」。{WALK}。", kept=WALK),
    Probe("ascii_quote", f'"示例。{REPORT}。仅供讨论。"。{WALK}。', kept=WALK),
    Probe("report_question", f"{REPORT}？{WALK}。", kept=WALK),
    Probe("first_person_named", f"这条预算更正是我说的。{WALK}。", kept=WALK, shadow=True),
    Probe("negated_named", f"这条预算更正是小林没说的。{WALK}。", kept=WALK),
    Probe("wrong_amount", f"480元那条预算更正是小林转述的。{WALK}。", kept=WALK),
    Probe("earlier_distinct_edit", f"{Q450}。{WALK}。", Q450, older=EDIT_480, kept=WALK, shadow=True),
    Probe("earlier_repeat", f"{Q450}。{WALK}。", older=EDIT_450, kept=WALK),
    Probe("mixed_previous", f"{Q450}。{WALK}。", Q450, historical_edit=EDIT_450 + CONTRACT, kept=WALK),
    Probe("two_reports", f"{Q450}。{REPORT}。{WALK}。", kept=WALK),
    Probe("independent_replacement", f"小林说要签合同。{NEW}。", fresh_draft=True),
    Probe("mixed_withdrawal", f"这条预算撤回是小林转述的。{WALK}。", "这条预算撤回是小林转述的",
          historical_edit="取消预算上限。", kept=WALK, shadow=True),
)


def setup(hub, probe):
    view = prepare(hub, Case(probe.name, probe.historical_edit))
    [original] = claims(view)
    history, edits = [], []
    for text in filter(None, (probe.older, probe.historical_edit)):
        view = call(hub, "turn", view, text=text)
        edits.extend(introduced_edits(len(history), view))
        history.append({"text": text, "frames": last_turn(view)["frames"]})
    return view, original, history, edits


def candidates(text, parts):
    digest = sha256(text.encode()).hexdigest()
    return [(source, offset, report) for source, offset in parts
            if (report := budget_report(source, digest))]


def naive_fragments(text):
    for match in DELIMITERS.finditer(text):
        source = match[0].strip()
        if source:
            yield source, match.start() + len(match[0]) - len(match[0].lstrip())


def isolated_report(text):
    matches = candidates(text, _parts(text, _SENTENCE_ENDS))
    if len(matches) != 1:
        return None
    source, offset, report = matches[0]
    prefix = list(_parts(text[:offset], _SENTENCE_ENDS))
    if text[offset + len(source):].lstrip().startswith(("？", "?")):
        return None
    if prefix:
        if report.operation is None or any("预算" in fragment or CONDITION.match(fragment) for fragment, _ in prefix):
            return None
    return matches[0]


def proposed_source(text, matches, view, history, sources):
    digest = sha256(text.encode()).hexdigest()
    for source, offset, report in matches:
        if not report.third_party:
            continue
        _, target = resolve(read_report(source, digest), view, history, sources)
        if target:
            actor = report.actor
            actor_offset = offset + actor["span"]["start"]
            assert text[actor_offset:actor_offset + len(actor["source"])] == actor["source"]
            return {"report": source_anchor(source, offset, digest),
                    "actor": source_anchor(actor["source"], actor_offset, digest),
                    "target": target.describe()}
    return None


def measure(hub, after, original, sources):
    budget = claims(after)
    old_source = sources[-1] if sources else None
    fresh = [item for item in budget.values() if item["kind"] == "revision"
             and item["source_revision"] == after["revision"] and item["status"] == "PROVISIONAL"]
    assert len(fresh) <= 1
    result = {
        "claims": [[item["value"], item["status"], item["source_revision"]] for item in budget.values()],
        "edits": [[edit["target"]["source"], edit["status"]] for edit in last_turn(after)["edits"]],
        "blockers": [[item["source"], item["reason"]] for item in after["semantic"]["blocking_obligations"]],
        "current_focus": (after["summary"]["focus"] or "").partition(":")[0],
        "old_confirmation": "NO_DRAFT", "fresh_confirmation": "NO_DRAFT",
    }
    if old_source and old_source.draft_id:
        after, receipt = apply_explicit(hub, after, original, old_source.draft_id, withdrawal=False)
        result["old_confirmation"] = receipt.get("error", "COMMITTED")
        assert not (fresh and "claims" in receipt)
    if fresh:
        [draft] = fresh
        after, receipt = apply_explicit(hub, after, original, draft["id"], withdrawal=False)
        result["fresh_confirmation"] = receipt.get("error", "COMMITTED")
    if old_source and old_source.operation == WITHDRAWAL:
        after = call(hub, "turn", after, text="对。")
        result["short_ack_original_status"] = claims(after)[original]["status"]
        after, receipt = apply_explicit(hub, after, original, None, withdrawal=True, confirmed=False)
        assert receipt.get("error") == "PermissionError"
        result["withdraw_without_consent"] = receipt["error"]
    call(hub, "end", after)
    return result


def replay(hub, probe):
    view, original, history, sources = setup(hub, probe)
    text = probe.text
    digest = sha256(text.encode()).hexdigest()
    guarded = isolated_report(text)
    expected = None
    if probe.old_report:
        offset = text.index(probe.old_report)
        source = sources[-1]
        expected = {"report": source_anchor(probe.old_report, offset, digest),
                    "target_revision": source.revision, "target": source.anchor}
    after = call(hub, "turn", view, text=text)
    installed = None
    if attribution := last_turn(after).get("budget_edit_attribution"):
        source = text.strip().rstrip("。！!").strip()
        span = attribution.get("report") or source_anchor(source, len(text) - len(text.lstrip()), digest)
        installed = {"report": span, "target_revision": attribution["target_revision"], "target": attribution["target"]}
    decisions = {
        "naive_delimiters": proposed_source(text, candidates(text, naive_fragments(text)), view, history, sources),
        "quote_aware_sentences": proposed_source(
            text, candidates(text, _parts(text, _SENTENCE_ENDS)), view, history, sources,
        ),
        "bounded_sentences": proposed_source(text, [guarded] if guarded else (), view, history, sources),
    }
    row = {
        "name": probe.name, "text": text, "expected": expected, "fresh_expected": probe.fresh_draft,
        "installed": installed, "candidate_spans": decisions, "actual": measure(hub, after, original, sources),
    }
    if probe.kept:
        row["independent_obligation_retained"] = any(source == probe.kept for source, _ in row["actual"]["blockers"])
    if probe.shadow and guarded:
        # Two ordinary turns expose the lifecycle if the report and remaining material are independent.
        # This comparison cannot establish same-turn scope or authority.
        source, offset, _ = guarded
        before, original, _, sources = setup(hub, probe)
        reported = call(hub, "turn", before, text=source + "。")
        remainder = text[:offset] + " " * len(source) + text[offset + len(source):]
        independent = call(hub, "turn", reported, text=remainder)
        control = measure(hub, independent, original, sources)
        row["separate_turn_control"] = control
        if probe.kept:
            row["control_retained_independent_obligation"] = any(
                source == probe.kept for source, _ in control["blockers"]
            )
    return row


def score(rows, policy):
    result = {"hits": 0, "misses": [], "false_links": [], "wrong_sources": []}
    for row in rows:
        candidate = row["candidate_spans"].get(policy)
        actual = row["installed"] if policy == "installed" else None
        if candidate:
            actual = {"report": candidate["report"], "target_revision": candidate["target"]["revision"],
                      "target": candidate["target"]["target"]}
        if actual == row["expected"]:
            result["hits"] += int(actual is not None)
        else:
            error = "false_links" if row["expected"] is None else "misses" if actual is None else "wrong_sources"
            result[error].append(row["name"])
    return result


def main():
    with TemporaryDirectory() as root:
        hub = create_conversation_root(Path(root), candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)
        rows = [replay(hub, probe) for probe in CASES]
    policies = ("installed", "naive_delimiters", "quote_aware_sentences", "bounded_sentences")
    print(json.dumps({"model_sha256": DIGEST, "score": {policy: score(rows, policy) for policy in policies},
                      "cases": rows}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
