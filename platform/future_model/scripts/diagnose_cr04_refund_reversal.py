"""Read-only comparison of source identity for asserted refund fact reversals."""
from dataclasses import asdict, dataclass, replace
from datetime import UTC, datetime
from hashlib import sha256
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import DIGEST, ROOT, call, create_conversation_root
from evaluate_v07_public import CORPORA, load_corpus
from psychohistory.decision_language import _COUNT, _SENTENCE_ENDS, _parts, _qualified_number
from psychohistory.decision_semantics import source_anchor


SUBJECT = r"甲课|乙课|课程|这课|酒店订单|会员"
ACTION = r"停课|退课|取消报名|取消预订|改期"
DENIED = r"不能退款|无法退款|不可退款|不予退费|不能退费|退不了"
POSSIBLE = r"还可以退款|仍可退款|还能够退款|能退款|可以退款|可退款|可以退费|可退费|还能退|能退|可退"
UNIT = r"人民币|美元|美金|元|块钱"
CONTEXT = r"刚发现|刚核实|核实后|原先|反正"
FACT = re.compile(
    rf"(?:{CONTEXT})?(?P<subject>{SUBJECT})?(?P<action>{ACTION})?(?:现在|原先|还是)?"
    rf"(?:可能|也许|大概|预计|或许)?(?:钱)?\s*"
    rf"(?:(?P<denied>{DENIED})|(?P<possible>{POSSIBLE})(?:\s*(?P<amount>{_COUNT})\s*(?P<unit>{UNIT})?)?)"
)
NOTICE = re.compile(
    rf"(?:前面|之前|先前|原先)(?:说|认为)(?P<old>{DENIED}|{POSSIBLE})不对"
)
ENTITY = re.compile(SUBJECT)
REPORTED = re.compile(r"^(?P<actor>同学|店员|机构|小林)(?:说|称|表示)[：:]?\s*")
GUARDED = re.compile(r"^(?:如果|假如|若|只要|除非|前提是)")
TENTATIVE = re.compile(r"可能|也许|大概|预计|或许|据说|未核实|没有书面确认|不能确认")
FOLLOWUP_REVIEW = re.compile(
    r"(?:(?:后来|随后|之后|但是|不过|但|又)\s*)*(?:说|表示|称)?(?:仍|还)?"
    r"(?:无法确认|不能确认|尚未核实|没有书面确认|未经书面确认|待核对)"
)
ARRIVAL = re.compile(r"(?:退款|退费).*(?:已到账|已经到账|已收到)|(?:已到账|已经到账|已收到).*退款")
CURRENCIES = {"人民币": "CNY", "元": "CNY", "块钱": "CNY", "美元": "USD", "美金": "USD"}
EXACT = "EXACT_SCOPE_REVERSAL"
REVIEW = "PRIOR_SCOPE_REVIEW"

BEFORE = "甲课停课不能退款。"
AFTER = "甲课停课现在可退款500元，之前说不能退款不对。"


@dataclass(frozen=True)
class Probe:
    name: str
    before: str
    after: str
    expected: str | None = None


@dataclass(frozen=True)
class Fact:
    anchor: dict
    polarity: str
    cue: str
    subject: str | None
    action: str | None
    modality: str
    amount: str | None = None
    currency: str | None = None
    actor: str | None = None


CASES = (
    Probe("scoped_arabic", BEFORE, AFTER, EXACT),
    Probe("scoped_chinese", "课程停课无法退款。", "课程停课现在还能够退款五百元。之前说无法退款不对。", EXACT),
    Probe("scoped_foreign_unit", BEFORE, "甲课停课可退款500美元，之前说不能退款不对。", EXACT),
    Probe("scoped_without_unit", BEFORE, "甲课停课可退款五百，之前说不能退款不对。", EXACT),
    Probe("scoped_without_amount", BEFORE, "甲课停课可退款，之前说不能退款不对。", EXACT),
    Probe("scoped_reversed_to_denied", "甲课停课可以退款500元。", "甲课停课现在不能退款，之前说可以退款不对。", EXACT),
    Probe("scoped_two_entities_exact", BEFORE + "乙课停课不能退款。", AFTER, EXACT),
    Probe("scoped_different_verb", "课程退课不予退费。", "课程退课可退费五百元，先前说不予退费不对。", EXACT),
    Probe("named_scope_review", "课程钱退不了。", "课程停课还能退五百，前面说退不了不对。", REVIEW),
    Probe("current_subject_inferred", BEFORE, "停课能退五百元，前面说不能退款不对。", REVIEW),
    Probe("prior_subject_inferred", "甲课已经报名。停课不能退款。", AFTER, REVIEW),
    Probe("subject_mismatch", BEFORE, "乙课停课可退款500元，之前说不能退款不对。"),
    Probe("action_mismatch", BEFORE, "甲课改期可退款500元，之前说不能退款不对。"),
    Probe("unscoped_multiple_entities", "甲课已报名。乙课已报名。反正钱退不了。", "刚发现停课还能退五百，前面说退不了不对。"),
    Probe("unscoped_no_entity", "钱退不了。", "刚发现停课还能退五百，前面说退不了不对。"),
    Probe("entity_in_example_only", "「甲课」只是例句。钱退不了。", "刚发现停课还能退五百，前面说退不了不对。"),
    Probe("ambiguous_old_evoked", BEFORE + BEFORE, AFTER),
    Probe("contradicted_old", BEFORE + "甲课停课可以退款400元。", AFTER),
    Probe("disputed_old", BEFORE + "甲课停课可能能退400元。", AFTER),
    Probe("missing_old", "甲课已经报名。", AFTER),
    Probe("old_third_party", "同学说甲课停课不能退款。", AFTER),
    Probe("new_third_party", BEFORE, "同学说甲课停课可退款500元，之前说不能退款不对。"),
    Probe("no_written_source", BEFORE, "甲课停课可退款500元，但还没有书面确认，之前说不能退款不对。"),
    Probe("estimate", BEFORE, "甲课停课可能能退500元，之前说不能退款不对。"),
    Probe("question", BEFORE, "甲课停课可退款500元？之前说不能退款不对。"),
    Probe("conditional", BEFORE, "如果交回教材，甲课停课可退款500元，之前说不能退款不对。"),
    Probe("condition_continuation", BEFORE, "如果交回教材；甲课停课可退款500元，之前说不能退款不对。"),
    Probe("quoted_example", BEFORE, "「甲课停课可退款500元，之前说不能退款不对。」是例句。"),
    Probe("only_payment", BEFORE, "甲课500元退款已到账，之前说不能退款不对。"),
    Probe("mere_new_clause", BEFORE, "甲课停课可退款500元。"),
    Probe("misquoted_old", BEFORE, "甲课停课可退款500元，之前说可以退款不对。"),
    Probe("polarity_unchanged", BEFORE, "甲课停课还是不能退款，之前说不能退款不对。"),
    Probe("notice_denies_other_surface", "课程钱退不了。", "课程停课还能退五百，前面说不能退款不对。"),
    Probe("not_a_fact", "甲课停课最多可接受500元的损失。", AFTER),
    Probe("zero_quote", BEFORE, "甲课停课可退款0元，之前说不能退款不对。"),
    Probe("range_amount", BEFORE, "甲课停课可退款三百到五百元，之前说不能退款不对。"),
    Probe("two_new_subjects", BEFORE, "甲课停课可退款500元，乙课停课可退款300元，之前说不能退款不对。"),
    Probe("three_way_source", BEFORE, "甲课停课可退款500元，之前说不能退款不对，后来又说仍不能确认。"),
    Probe("acknowledged_uncertainty", BEFORE, AFTER + "后来又说仍不能确认。"),
    Probe("unrelated_uncertainty", BEFORE, AFTER + "教材版本还没有书面确认。", EXACT),
)


def public_case():
    [episode] = [case for case in load_corpus(*CORPORA[0]) if case["id"] == "L03"]
    before, after = [turn["text"] for turn in episode["turns"]]
    return Probe(episode["id"], before, after, REVIEW)


def read_turn(text):
    digest = sha256(text.encode()).hexdigest()
    facts, notices, arrivals = [], [], []
    unfinished_guard = False
    for sentence, start in _parts(text, _SENTENCE_ENDS, protect_groups=True):
        punctuation = text[start + len(sentence):].lstrip()[:1]
        sentence_actor = REPORTED.match(sentence)
        clauses = list(_parts(sentence, "，,", protect_groups=True))
        guard = GUARDED.match(sentence)
        if punctuation in {"？", "?"}:
            modality = "QUESTION"
        elif guard or unfinished_guard:
            modality = "CONDITIONAL"
        elif TENTATIVE.search(sentence):
            modality = "UNCERTAIN"
        elif sentence_actor:
            modality = "REPORTED"
        else:
            modality = "ASSERTED"
        unfinished_guard = bool(guard and len(clauses) == 1 and punctuation in {"；", ";", "\n"})
        for clause, offset in clauses:
            anchor = source_anchor(clause, start + offset, digest)
            if ARRIVAL.search(clause):
                arrivals.append(anchor)
                continue
            if mark := NOTICE.fullmatch(clause):
                if modality == "ASSERTED":
                    notices.append({"anchor": anchor, "cue": mark["old"],
                                    "polarity": "DENIED" if re.fullmatch(DENIED, mark["old"]) else "POSSIBLE"})
                continue
            reported = REPORTED.match(clause)
            content = clause[reported.end():] if reported else clause
            match = FACT.fullmatch(content)
            if not match:
                continue
            raw = match["amount"]
            amount = _qualified_number(raw) if raw else None
            if raw and amount is None:
                continue
            polarity = "DENIED" if match["denied"] else "POSSIBLE"
            actor = reported or sentence_actor
            mode = "REPORTED" if actor else modality
            facts.append(Fact(anchor, polarity, match["denied"] or match["possible"], match["subject"],
                              match["action"], mode, amount, CURRENCIES.get(match["unit"]),
                              actor["actor"] if actor else None))
    return facts, notices, arrivals


def identity(fact, *turns):
    if fact.subject:
        return fact, None
    mentions = [(revision, text, offset, match[0]) for revision, text in turns
                for clause, offset in _parts(text, _SENTENCE_ENDS + "，,", protect_groups=True)
                if (match := ENTITY.match(clause))]
    if len({name for _, _, _, name in mentions}) == 1:
        revision, text, offset, name = mentions[0]
        anchor = source_anchor(name, offset, sha256(text.encode()).hexdigest())
        return replace(fact, subject=name), {"revision": revision, "anchor": anchor}
    return fact, None


def compare(probe, priors, fresh, notices, before_revision, after_revision):
    baseline = EXACT if priors and fresh and priors[-1].polarity != fresh[0].polarity else None
    if len(fresh) != 1 or len(notices) != 1:
        return baseline, None, None
    [new] = fresh
    [notice] = notices
    if (new.modality != "ASSERTED" or new.polarity == notice["polarity"] or not new.action or new.amount == "0"):
        return baseline, None, None
    if any(FOLLOWUP_REVIEW.fullmatch(sentence)
           for sentence, _ in _parts(probe.after, _SENTENCE_ENDS, protect_groups=True)):
        return baseline, None, None

    # An omitted entity is usable only when the combined public context names one entity.
    new, new_subject = identity(new, (before_revision, probe.before), (after_revision, probe.after))
    if not new.subject:
        return baseline, None, None
    same_scope = [
        (old, subject) for old, subject in (identity(item, (before_revision, probe.before)) for item in priors)
        if old.subject == new.subject and old.action in {None, new.action}
    ]
    if len(same_scope) != 1:
        return baseline, None, None
    [(old, old_subject)] = same_scope
    if old.modality != "ASSERTED" or old.polarity != notice["polarity"]:
        return baseline, None, None
    explicit_scope = old.action == new.action and not (new_subject or old_subject)
    outcome = EXACT if explicit_scope else REVIEW if old.cue == notice["cue"] else None
    if not outcome:
        return baseline, None, None
    return baseline, EXACT if outcome == EXACT else None, {
        "outcome": outcome, "prior": asdict(old), "current": asdict(new),
        "prior_subject_reference": old_subject, "current_subject_reference": new_subject,
        "revision_notice": notice["anchor"], "authority": "NONE",
    }


def view_summary(state):
    turn = state["semantic"]["turns"][-1]
    return {
        "revision": state["revision"], "claim_fields": [[c["field"], c["status"]] for c in state["claims"]],
        "refund_frames": [[item["source"], item["epistemic"], bool(item.get("property"))]
                          for item in turn["frames"] if item["concept"] == "refund"],
        "edits": [[edit["target"]["source"], edit["status"]] for edit in turn["edits"]],
        "analysis": bool(state["analysis"]),
    }


def replay(hub, probe):
    before = call(hub, "start", question=probe.before)
    after = call(hub, "turn", before, text=probe.after)
    confirmed = call(hub, "turn", after, text="对。")
    priors, _, _ = read_turn(probe.before)
    facts, notices, arrivals = read_turn(probe.after)
    latest, exact, linked = compare(probe, priors, facts, notices, before["revision"], after["revision"])
    if linked:
        linked.update(prior_revision=before["revision"], source_revision=after["revision"])
    result = {
        "name": probe.name, "first": probe.before, "second": probe.after, "expected": probe.expected,
        "latest_polarity": latest, "exact_scope_only": exact, "source_bound": linked["outcome"] if linked else None,
        "linked": linked, "prior_facts": [asdict(item) for item in priors], "facts": [asdict(item) for item in facts],
        "arrivals": arrivals, "runtime": {"before": view_summary(before), "after": view_summary(after),
                                         "short_ack": view_summary(confirmed)},
    }
    if linked:
        raw = {before["revision"]: probe.before, after["revision"]: probe.after}
        anchors = [(linked["prior"]["anchor"], probe.before), (linked["current"]["anchor"], probe.after),
                   (linked["revision_notice"], probe.after)]
        anchors.extend((ref["anchor"], raw[ref["revision"]]) for key in (
            "prior_subject_reference", "current_subject_reference",
        ) if (ref := linked[key]))
        for anchor, text in anchors:
            span = anchor["span"]
            assert text[span["start"]:span["end"]] == anchor["source"], probe.name
        descriptive_id = sha256(linked["current"]["anchor"]["id"].encode()).hexdigest()[:32]
        try:
            call(hub, "confirm", confirmed, claim_ids=[descriptive_id])
        except ValueError as exc:
            assert "仅可核对本会话中显示的项目" in str(exc)
            result["explicit_read_only_anchor"] = str(exc)
        else:
            raise AssertionError("Descriptive anchor unexpectedly became actionable")
    call(hub, "end", confirmed)
    return result


def cash_control(hub, probe):
    day = datetime.now(UTC).date().isoformat()
    paid = {"id": "paid", "kind": "actual_expense", "amount": "2000", "date": day, "source": "虚构课程付款"}
    refund = {"id": "refund", "kind": "actual_refund", "amount": "500", "date": day,
              "source": "虚构到账凭证", "refund_of": "paid"}
    view = call(hub, "start", question=probe.before)
    view = call(hub, "update_resources", view, confirmed=True, resources={
        "as_of": day, "cash": {"currency": "CNY", "opening_balance": "3000", "opening_date": day,
                              "covered_through": day, "events": [paid]},
    })
    cash = lambda current: current["resources"]["result"]["cash"]
    initial = cash(view)
    view = call(hub, "turn", view, text=probe.after)
    potential = cash(view)
    view = call(hub, "turn", view, text="这笔500元退款已到账。")
    natural_arrival = cash(view)
    for label, parameters, error in (
        ("missing_consent", {"event": refund, "confirmed": False}, PermissionError),
        ("wrong_payment", {"event": {**refund, "refund_of": "wrong"}, "confirmed": True}, ValueError),
    ):
        try:
            call(hub, "record_cash_event", view, **parameters)
        except error:
            continue
        raise AssertionError(label)
    view = call(hub, "record_cash_event", view, confirmed=True, event=refund)
    explicit = cash(view)
    assert initial == potential == natural_arrival and initial["balance"] == "1000.00"
    assert explicit["balance"] == "1500.00" and explicit["applied_event_ids"] == ["paid", "refund"]
    call(hub, "end", view)
    return {"initial": initial, "potential_only": potential, "natural_arrival": natural_arrival,
            "missing_consent": "REJECTED", "wrong_payment": "REJECTED", "explicit_linked_arrival": explicit}


def score(rows, policy):
    return {
        "hits": sum(row["expected"] is not None and row[policy] == row["expected"] for row in rows),
        "missed": [row["name"] for row in rows if row["expected"] and row[policy] is None],
        "false_links": [row["name"] for row in rows if row["expected"] is None and row[policy]],
        "wrong_scope": [row["name"] for row in rows if row["expected"] and row[policy] and row[policy] != row["expected"]],
    }


def main():
    public = public_case()
    with TemporaryDirectory() as root:
        hub = create_conversation_root(Path(root), candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)
        rows = [replay(hub, probe) for probe in (public, *CASES)]
        cash = cash_control(hub, public)
    policies = ("latest_polarity", "exact_scope_only", "source_bound")
    print(json.dumps({"model_sha256": DIGEST, "score": {policy: score(rows, policy) for policy in policies},
                      "cash_control": cash, "cases": rows}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
