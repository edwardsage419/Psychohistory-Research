"""Source-grounded repair quotes with no authority to change evidence or plans."""

from hashlib import sha256
import re

from .decision_language import _COUNT, _GUARD_OPENERS, _SENTENCE_ENDS, _SUFFIX_GUARD, _parts, _qualified_number
from .decision_quantities import currency_unit, money_is_ambiguous
from .decision_semantics import CNY, NON_CNY, REPORTING_CUES, external_attribution, source_anchor


_REPAIR = r"(?:维修|修理|修)(?:旧|现有|这台|那台|甲|乙|丙)?(?:相机|镜头|电脑|手机|打印机)"
_MENTION = re.compile(_REPAIR)
_PLAN = re.compile(
    rf"(?:考虑|计划|想|准备|选择)?(?P<repair>{_REPAIR})"
    rf"(?:(?:的)?(?:费用|成本|价格|维修费))?"
    rf"(?:(?:大约|约|估计|需要|要|为|是)\s*{_COUNT}\s*(?:{CNY}|{NON_CNY})?)?"
)
_VENDOR = r"(?:维修店|维修商|维修中心|修理店|维修人员|维修师傅)(?:[A-Z甲乙丙])?"
_MONEY = rf"(?:{NON_CNY}|{CNY})"
_HEDGE = r"可能|或许|大概|大约|估计|预计|暂估"
_QUOTE = re.compile(
    rf"(?P<actor>{_VENDOR})\s*(?P<cue>口头报价|口头说|(?:给了|提供了|发来)?书面报价|报价|说|称|表示)\s*[:：]?\s*"
    rf"(?P<target>{_REPAIR})?(?:的?(?:报价|维修费|费用))?\s*"
    rf"(?P<uncertainty>{_HEDGE})?\s*(?:需要|要|是|为)?\s*(?P<estimate>{_HEDGE})?\s*"
    rf"(?P<prefix>{_MONEY})?\s*(?P<number>{_COUNT})\s*(?P<suffix>{_MONEY})?",
    re.IGNORECASE,
)
_NO_DOCUMENT = re.compile(r"(?:但|但是|不过)?\s*(?:还|仍|暂|尚)?(?:没有|没拿到|未收到|无)(?:任何)?书面报价")
_REVIEW_SCOPE = re.compile(r"(?:但|但是|不过)?(?:我|本人)?(?:仍|还|尚)?(?:没核实|未核实|不能确认|无法确认|有待核实)")
_CONSEQUENT = re.compile(r"就|才|则|那么|否则")
_QUESTION_SUFFIX = re.compile(r"(?:对吗|是吗|吗|么|吧)$")
_WEAK_END = {"；", ";", "\n"}


def _anchor(match, name, offset, digest):
    value = match[name]
    return source_anchor(value, offset + match.start(name), digest) if value else None


def _repair_key(value):
    return re.sub(r"^(?:维修|修理|修)", "修", value)


def repair_mentions(text, raw):
    """Keep exact source spans so nearby but competing plans remain visible."""
    digest = raw["raw_sha256"]
    return [{"key": _repair_key(match[0]), "anchor": source_anchor(match[0], match.start(), digest),
             "source_revision": raw["revision"]} for match in _MENTION.finditer(text)]


def _sentences(text):
    return [([(clause, start + offset) for clause, offset in _parts(sentence, "，,", protect_groups=True)],
             text[start + len(sentence):].lstrip(" \t\r")[:1])
            for sentence, start in _parts(text, _SENTENCE_ENDS, protect_groups=True)]


def _guard_clause(clause):
    if _SUFFIX_GUARD.fullmatch(clause):
        return True
    prefix = _GUARD_OPENERS.match(clause)
    return bool(prefix and not _CONSEQUENT.search(clause, prefix.end()))


def _relay_header(clause):
    text = clause.rstrip(":：").strip()
    relay = external_attribution(text)
    return bool(relay and relay.span() == (0, len(text)) and relay["cue"] in REPORTING_CUES)


def _qualifiers(clauses, digest):
    document, guard = None, None
    unresolved = False
    consumed = 0
    for clause, offset in clauses:
        if _NO_DOCUMENT.fullmatch(clause):
            document = source_anchor(clause, offset, digest)
        elif _REVIEW_SCOPE.fullmatch(clause):
            unresolved = True
        elif _guard_clause(clause):
            guard = source_anchor(clause, offset, digest)
        else:
            break
        consumed += 1
    return document, guard, unresolved, consumed


def _prior_target(previous, raw):
    if previous is None:
        return None
    text, prior = previous
    if (prior["session_instance"] != raw["session_instance"]
            or prior["authority_generation"] != raw["authority_generation"]
            or prior["turn_index"] + 1 != raw["turn_index"] or prior["revision"] >= raw["revision"]
            or sha256(text.encode()).hexdigest() != prior["raw_sha256"]):
        return None
    mentions = repair_mentions(text, prior)
    if len({item["key"] for item in mentions}) != 1:
        return None
    plans = []
    guarded = False
    sentences = _sentences(text)
    for index, (clauses, delimiter) in enumerate(sentences):
        local_guard = any(_guard_clause(part) for part, _ in clauses)
        following = sentences[index + 1][0] if index + 1 < len(sentences) and delimiter in _WEAK_END else ()
        suffix_guard = bool(following and _guard_clause(following[0][0]))
        if not (guarded or local_guard or suffix_guard or delimiter in {"？", "?"}):
            plans.extend(_anchor(match, "repair", offset, prior["raw_sha256"])
                         for part, offset in clauses if (match := _PLAN.fullmatch(part)))
        guarded = local_guard and len(clauses) == 1 and delimiter in _WEAK_END
    if len(plans) != 1:
        return None
    return {"key": _repair_key(plans[0]["source"]), "anchor": plans[0], "origin": "PRIOR_UNIQUE",
            "source_revision": prior["revision"]}


def _quote_receipt(match, clause, offset, raw, *, scope, guard, document, prior_target):
    value = _qualified_number(match["number"])
    if value is None:
        return None
    digest = raw["raw_sha256"]
    currencies = [anchor for name in ("prefix", "suffix") if (anchor := _anchor(match, name, offset, digest))]
    units = {currency_unit(anchor["source"]) for anchor in currencies}
    currency = next(iter(units)) if len(units) == 1 else None
    if money_is_ambiguous(currency):
        currency = None
    target = None
    if anchor := _anchor(match, "target", offset, digest):
        target = {"key": _repair_key(anchor["source"]), "anchor": anchor, "origin": "EXPLICIT",
                  "source_revision": raw["revision"]}
    elif scope == "REPORTED":
        target = prior_target
    cue = match["cue"]
    written = "书面" in cue
    evidence = ("CONFLICTING_DOCUMENT_REPORTS" if document and written else
                "NO_WRITTEN_QUOTE_REPORTED" if document else "WRITTEN_QUOTE_REPORTED" if written else
                "ORAL_QUOTE_REPORTED" if "口头" in cue else "UNSPECIFIED")
    needs_review = ["VERIFY_USER_ADOPTION"]
    if not currency:
        needs_review.append("VERIFY_CURRENCY")
    if not target:
        needs_review.append("VERIFY_SUBJECT")
    if not written or document:
        needs_review.append("VERIFY_QUOTE_DOCUMENT")
    if scope != "REPORTED":
        needs_review.append("VERIFY_QUOTE_SCOPE")
    return {"anchor": source_anchor(clause, offset, digest), "actor": _anchor(match, "actor", offset, digest),
            "cue": _anchor(match, "cue", offset, digest), "source_revision": raw["revision"], "scope": scope,
            "target": target, "guard": guard, "evidence": evidence, "document_status": document,
            "amount": {"value": value, "number": _anchor(match, "number", offset, digest),
                       "currency": currency, "currency_anchors": currencies},
            "needs_review": needs_review, "authority": "NONE"}


def vendor_quote_semantics(text, raw, *, previous=None):
    """Describe an explicitly reported quote while leaving the ledger unchanged."""
    if not re.search(_VENDOR, text, re.IGNORECASE):
        return {}
    digest = raw["raw_sha256"]
    target = _prior_target(previous, raw)
    if target and any(mention["key"] != target["key"] for mention in repair_mentions(text, raw)):
        target = None
    candidates = []
    preceding_guard = None
    preceding_relay = False
    sentences = _sentences(text)
    for sentence_index, (clauses, delimiter) in enumerate(sentences):
        guard = preceding_guard
        for index, (clause, offset) in enumerate(clauses):
            if _guard_clause(clause):
                guard = source_anchor(clause, offset, digest)
                continue
            question_word = _QUESTION_SUFFIX.search(clause)
            statement = clause[:question_word.start()].rstrip() if question_word else clause
            if not (match := _QUOTE.fullmatch(statement)):
                continue
            trailing = clauses[index + 1:]
            if not trailing and delimiter in _WEAK_END and sentence_index + 1 < len(sentences):
                trailing = sentences[sentence_index + 1][0]
            document, suffix_guard, unresolved, consumed = _qualifiers(trailing, digest)
            quote_guard = guard or suffix_guard
            inline_check = (len(trailing) == consumed + 1 and _QUESTION_SUFFIX.fullmatch(trailing[consumed][0]))
            question = question_word or inline_check or delimiter in {"？", "?"} and consumed == len(trailing)
            scope = ("QUESTION" if question else "CONDITIONAL" if quote_guard else
                     "UNCERTAIN" if preceding_relay or unresolved or match["uncertainty"] or match["estimate"] else "REPORTED")
            receipt = _quote_receipt(match, clause, offset, raw, scope=scope, guard=quote_guard,
                                     document=document, prior_target=target)
            if receipt:
                candidates.append(receipt)
        preceding_guard = guard if (len(clauses) == 1 and delimiter in _WEAK_END
                                    and _guard_clause(clauses[0][0])) else None
        preceding_relay = bool(len(clauses) == 1 and delimiter in _WEAK_END and _relay_header(clauses[0][0]))
    return {"vendor_quote_candidates": candidates} if candidates else {}
