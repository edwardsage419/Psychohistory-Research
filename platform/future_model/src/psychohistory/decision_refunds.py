"""Source-grounded refund observations with no ledger or cash authority."""
from dataclasses import asdict, dataclass, replace
import re

from .decision_language import _COUNT, _GUARD_OPENERS, _SENTENCE_ENDS, _SUFFIX_GUARD, _parts, _qualified_number
from .decision_semantics import source_anchor


_SUBJECT = r"[甲乙丙丁戊己庚辛]课|课程|这课|酒店订单|会员"
_ACTION = r"停课|退课|取消报名|取消预订|改期"
_DENIED = r"不能退款|无法退款|不可退款|不予退费|不能退费|退不了"
_POSSIBLE = r"还可以退款|仍可退款|还能够退款|能退款|可以退款|可退款|可以退费|可退费|还能退|能退|可退"
_UNITS = {"人民币": "CNY", "元": "CNY", "块钱": "CNY", "美元": "USD", "美金": "USD"}
_AMOUNT = rf"(?P<amount>{_COUNT})\s*(?P<unit>{'|'.join(_UNITS)})?"
_ELIGIBILITY = re.compile(
    rf"(?:刚发现|刚核实|核实后|原先|反正)?(?P<subject>{_SUBJECT})?(?P<action>{_ACTION})?"
    rf"(?:现在|原先|还是)?(?:可能|也许|大概|预计|或许)?钱?\s*"
    rf"(?:(?P<denied>{_DENIED})|(?P<possible>{_POSSIBLE})(?:\s*{_AMOUNT})?)"
)
_ARRIVAL = re.compile(
    rf"(?P<subject>{_SUBJECT})?(?:这笔|该笔)?(?:{_AMOUNT})?(?:退款|退费)"
    r"(?P<arrival>已到账|已经到账|已收到)"
)
_NOTICE = re.compile(rf"(?:前面|之前|先前|原先)(?:说|认为)(?P<old>{_DENIED}|{_POSSIBLE})不对")
_ENTITY = re.compile(_SUBJECT)
_REPORT = re.compile(r"^(?P<actor>同学|店员|机构|小林)(?:说|称|表示)[：:]?\s*")
_UNCERTAIN = re.compile(r"可能|也许|大概|预计|或许|据说|未核实|没有书面确认|不能确认")
_REVIEW = re.compile(
    r"(?:(?:后来|随后|之后|但是|不过|但|又)\s*)*(?:说|表示|称)?(?:仍|还)?"
    r"(?:无法确认|不能确认|尚未核实|没有书面确认|未经书面确认|待核对)"
)


@dataclass(frozen=True)
class _RefundCandidate:
    anchor: dict
    kind: str
    cue: str
    polarity: str | None
    subject: str | None
    action: str | None
    modality: str
    amount: str | None
    currency: str | None
    actor: str | None
    guard: dict | None
    authority: str = "NONE"


def _scan_refund_turn(text, digest):
    candidates, notices = [], []
    unfinished_guard = None
    sentences = list(_parts(text, _SENTENCE_ENDS, protect_groups=True))
    for index, (sentence, start) in enumerate(sentences):
        delimiter = text[start + len(sentence):].lstrip(" \t\r")[:1]
        clauses = list(_parts(sentence, "，,", protect_groups=True))
        local_guard = next((source_anchor(clause, start + offset, digest)
                            for clause, offset in clauses
                            if _GUARD_OPENERS.match(clause) or _SUFFIX_GUARD.fullmatch(clause)), None)
        guard = local_guard or unfinished_guard
        if not guard and index + 1 < len(sentences):
            following, offset = sentences[index + 1]
            if _SUFFIX_GUARD.fullmatch(following):
                guard = source_anchor(following, offset, digest)
        unfinished_guard = local_guard if len(clauses) == 1 and delimiter in {"；", ";", "\n"} else None

        sentence_actor = _REPORT.match(sentence)
        if delimiter in {"？", "?"}:
            modality = "QUESTION"
        elif guard:
            modality = "CONDITIONAL"
        elif _UNCERTAIN.search(sentence):
            modality = "UNCERTAIN"
        elif sentence_actor:
            modality = "REPORTED"
        else:
            modality = "ASSERTED"
        for clause, offset in clauses:
            anchor = source_anchor(clause, start + offset, digest)
            if notice := _NOTICE.fullmatch(clause):
                if modality == "ASSERTED":
                    old = notice["old"]
                    notices.append((anchor, old, "DENIED" if re.fullmatch(_DENIED, old) else "POSSIBLE"))
                continue
            reported = _REPORT.match(clause)
            content = clause[reported.end():] if reported else clause
            match = _ELIGIBILITY.fullmatch(content) or _ARRIVAL.fullmatch(content)
            if not match:
                continue
            words = match.groupdict()
            raw_amount = words["amount"]
            amount = _qualified_number(raw_amount) if raw_amount else None
            if raw_amount and amount is None:
                continue
            arrival = words.get("arrival")
            polarity = None if arrival else "DENIED" if words["denied"] else "POSSIBLE"
            actor = reported or sentence_actor
            candidates.append(_RefundCandidate(
                anchor=anchor, kind="ARRIVAL_REPORT" if arrival else "ELIGIBILITY",
                cue=arrival or words["denied"] or words["possible"], polarity=polarity,
                subject=words["subject"], action=words.get("action"), modality="REPORTED" if actor else modality,
                amount=amount, currency=_UNITS.get(words["unit"]), actor=actor["actor"] if actor else None, guard=guard,
            ))
    return candidates, notices


def _subject_reference(candidate, *sources):
    if candidate.subject:
        return candidate, None
    matches = [(raw, offset, match[0]) for text, raw in sources
               for clause, offset in _parts(text, _SENTENCE_ENDS + "，,", protect_groups=True)
               if (match := _ENTITY.match(clause))]
    if len({name for _, _, name in matches}) != 1:
        return candidate, None
    raw, offset, name = matches[0]
    return replace(candidate, subject=name), {
        "revision": raw["revision"], "anchor": source_anchor(name, offset, raw["raw_sha256"]),
    }


def _refund_revision(text, raw, candidate, notice, previous):
    prior_text, prior_raw = previous
    if (prior_raw["session_instance"] != raw["session_instance"]
            or prior_raw["authority_generation"] != raw["authority_generation"]
            or prior_raw["revision"] >= raw["revision"]):
        return None
    notice_anchor, previous_cue, previous_polarity = notice
    if (candidate.kind != "ELIGIBILITY" or candidate.modality != "ASSERTED"
            or candidate.polarity == previous_polarity or not candidate.action or candidate.amount == "0"
            or any(_REVIEW.fullmatch(sentence) for sentence, _ in _parts(text, _SENTENCE_ENDS, protect_groups=True))):
        return None
    current, current_reference = _subject_reference(candidate, previous, (text, raw))
    if not current.subject:
        return None

    previous_candidates, _ = _scan_refund_turn(prior_text, prior_raw["raw_sha256"])
    scoped = [(old, reference) for old, reference in
              (_subject_reference(item, previous) for item in previous_candidates if item.kind == "ELIGIBILITY")
              if old.subject == current.subject and old.action in {None, current.action}]
    if len(scoped) != 1:
        return None
    [(prior, prior_reference)] = scoped
    if prior.modality != "ASSERTED" or prior.polarity != previous_polarity:
        return None
    exact = prior.action == current.action and prior_reference is None and current_reference is None
    if not exact and prior.cue != previous_cue:
        return None
    return {
        "outcome": "EXACT_SCOPE_REVERSAL" if exact else "PRIOR_SCOPE_REVIEW",
        "prior": asdict(prior), "current": asdict(current), "revision_notice": notice_anchor,
        "prior_subject_reference": prior_reference, "current_subject_reference": current_reference,
        "prior_revision": prior_raw["revision"], "source_revision": raw["revision"], "authority": "NONE",
    }


def refund_semantics(text, raw, *, previous=None):
    """Describe what the user said without adding evidence or applying money."""
    candidates, notices = _scan_refund_turn(text, raw["raw_sha256"])
    response = {"refund_candidates": [asdict(candidate) for candidate in candidates]} if candidates else {}
    if previous and len(candidates) == 1 and len(notices) == 1:
        if revision := _refund_revision(text, raw, candidates[0], notices[0], previous):
            response["refund_revision"] = revision
    return response
