"""User-addressed quantities that have no registered mathematical field."""
from decimal import Decimal
from hashlib import sha256
import re
from unicodedata import normalize

from .decision_language import _COUNT, _colon_clock_matches, _lexical_candidates, _qualified_number
from .decision_outlet_counts import OUTLET_COUNT_NAME, is_whole_item_count
from .decision_quantities import quantity_expression
from .decision_semantics import source_anchor
from .decision_tardiness import calendar_tardiness_days, named_tardiness_month


_NAME = r"[^「」。，！？；：,?!;:\r\n]{1,80}"
_QUOTED_SUBJECT = r"[^「」。，！？；,?!;\r\n]{1,80}"
_TARGET = rf"「(?P<subject>{_QUOTED_SUBJECT})」的「(?P<field>{_NAME})」"
_BARE_TARGET = r"(?P<subject>[\w· -]{1,40}?)的(?P<field>[\w· -]{1,40}?)"
_REFERENCE = {"前者": 0, "后者": 1, "後者": 1}
_VALUE = r"(?P<value>[^。！!？?；;，,\r\n]{1,160})"
_COMMANDS = (
    ("record", "记录{target}为" + _VALUE),
    ("replace", "把{target}(?P<marker>改为|改成)" + _VALUE),
    ("retract", "(?P<marker>撤回){target}"),
)
_PATTERNS = tuple((action, target == _BARE_TARGET, re.compile(pattern.replace("{target}", target)))
                  for target in (_TARGET, _BARE_TARGET) for action, pattern in _COMMANDS)
_RECALL = tuple(re.compile(r"(?:查|查看)(?:前次|以前)记录的" + pattern) for pattern in (_TARGET, _BARE_TARGET))
_ELLIPTIC_REPLACE = re.compile(r"(?P<marker>改成|改为)" + _VALUE)
_ELLIPTIC_RETRACT = re.compile(r"(?P<marker>撤回)刚才那项")
_INACTIVE = {"SUPERSEDED", "OBSOLETE", "WITHDRAWN", "DISMISSED"}


def _valid_subject(subject):
    separators = subject.count(":") + subject.count("：")
    return bool(subject) and (not separators or separators == sum(1 for _ in _colon_clock_matches(subject)))


def _standalone_quantity(raw, digest):
    quantities = _lexical_candidates(raw, digest, compose=True, qualify_unit_tails=True, extended_dimensions=True)
    return quantity_expression(raw, 0, quantities, digest)


def _named_command(source):
    for action, bare, pattern in _PATTERNS:
        if match := pattern.fullmatch(source):
            return action, bare, match
    return None


def _known_bare_address(command, claims):
    if not command:
        return []
    action, bare, match = command
    if not bare or action == "record":
        return []
    subject, name = (normalize("NFC", match[key].strip()) for key in ("subject", "field"))
    return [item for item in claims if item["subject"] == subject and item["field"] == "open_quantity:" + name
            and (item["status"] not in _INACTIVE or item["confirmed_at"])]


def _described_target(text, source, turn, digest):
    """Compose an earlier amount, entity expression and named property from the edit head."""
    if text.strip().removesuffix("。").rstrip() != source:
        return None
    start = text.find(source)
    span = {"start": start, "end": start + len(source)}
    edits = [item for item in turn.get("edits", ()) if item["target"]["span"] == span]
    if len(edits) != 1:
        return None
    [edit] = edits
    frame = next((item for item in turn.get("frames", ()) if item["span"] == span), None)
    if (not frame or frame["epistemic"] != "ASSERTED" or frame.get("guard") or frame.get("qualifier")
            or frame.get("actor") or frame["scope"] not in {"", "revision"} or frame["hard"]):
        return None
    marker = edit["marker"]["span"]
    if edit["operation"] == "replace" and source.startswith(("把", "将")):
        head_start = start + 1
        head = text[head_start:marker["start"]]
    elif edit["operation"] == "retract" and marker["start"] == start:
        head_start = marker["end"]
        head = text[head_start:span["end"]]
    else:
        return None
    old, article, nominal = head.partition("的那")
    noun, possessive, name = nominal.partition("的")
    if not (article and possessive and noun.isalpha() and re.fullmatch(_NAME, name)):
        return None
    amount = _standalone_quantity(old, digest)
    if (not amount or amount["kind"] == "range" or amount["period"] or not amount["unit"]
            or amount["anchor"]["source"] != old):
        return None
    noun_start = head_start + len(old) + len(article)
    name_start = noun_start + len(noun) + len(possessive)
    return {key: edit[key] for key in ("operation", "marker", "target", "authority")}, {
        "earlier_amount": {**amount, "anchor": source_anchor(old, head_start, digest)},
        "entity": source_anchor(noun, noun_start, digest),
        "property": source_anchor(name, name_start, digest),
        "authority": "NONE",
    }


def _described_priors(field, description, claims):
    amount = description["earlier_amount"]
    noun = normalize("NFC", description["entity"]["source"])
    names = {item["subject"] for item in claims if item["field"].startswith("open_quantity:")
             and item["confirmed_at"]}
    related = [item for item in _confirmed_field(field, claims) if item["unit"] == amount["unit"]
               and item["source_revision"] is not None and item["subject"].endswith(noun)]
    old_value = Decimal(amount["lower"])
    matches = [item for item in related if Decimal(item["value"]) == old_value]
    if noun in names:
        # A contradictory exact name must not silently select a suffix match.
        return matches if any(item["subject"] == noun for item in matches) else []
    return matches if len({item["subject"] for item in related}) >= 2 else []


def _confirmed_field(field, claims):
    return [item for item in claims if item["field"] == field and item["confirmed_at"]
            and item["status"] not in _INACTIVE and item.get("metadata", {}).get("channel") == "user_self_report"]


def open_quantity_command(text, turn, claims, *, recent_target=None, description_source=None):
    """Resolve a named target, declared pair reference, or immediate correction.

    Return None for other input, [] for a recognized command with no claim,
    or a provisional claim to be reviewed by the existing evidence host.
    """
    source = text.strip().removesuffix("。").rstrip()
    original = text if description_source is None else description_source
    command = _named_command(source)
    described = _described_target(original, source, turn, turn["raw_sha256"]) if "的那" in source else None
    if described:
        edit, description = described
        action = edit["operation"]
        name = normalize("NFC", description["property"]["source"])
        field = "open_quantity:" + name
        priors = _described_priors(field, description, claims)
        competing = _known_bare_address(command, claims)
        if competing and not priors:
            described = None
    if described:
        edit["open_quantity_description"] = description
        turn["edits"] = [item for item in turn["edits"] if item["target"]["span"] != edit["target"]["span"]]
        turn["edits"].append(edit)
        if len(priors) != 1 or competing:
            possible = priors + competing
            edit.update(status="AMBIGUOUS_TARGET" if possible else "UNRESOLVED_TARGET",
                        possible_claims=[item["id"] for item in possible],
                        possible_subjects=sorted({item["subject"] for item in possible}), needs_target=True)
            return []
        subject, reference = priors[0]["subject"], False
    else:
        if command:
            action, bare, match = command
            subject, name = (normalize("NFC", match[key].strip()) for key in ("subject", "field"))
            if not _valid_subject(subject) or not name:
                return []
            field = "open_quantity:" + name
            reference = bare and subject in _REFERENCE
            pair = turn.get("reference_pair")
            if reference and (action == "record" or not pair):
                turn["open_quantity_question"] = f"「{subject}」指哪个对象？请说明对象名称。"
                return []
            if reference:
                subject = pair[_REFERENCE[subject]]
            if bare and action != "record" and not any(c["field"] == field for c in claims):
                return None
        else:
            if not recent_target:
                return None
            if match := _ELLIPTIC_REPLACE.fullmatch(source):
                action = "replace"
            elif match := _ELLIPTIC_RETRACT.fullmatch(source):
                action = "retract"
            else:
                return None
            field, subject = recent_target
            name = field.removeprefix("open_quantity:")
            reference = True
        edit = None
        priors = [item for item in _confirmed_field(field, claims) if item["subject"] == subject]
    if action == "replace" and any(c["metadata"].get("tardiness") for c in priors):
        turn["open_quantity_question"] = "请从迟到天数的历史回执核对新值及其原记录。"
        return []
    digest = sha256(text.encode("utf-8")).hexdigest()
    proposed = {"kind": "fact", "role": "open_quantity", "field": field, "subject": subject, "source": source}
    if action != "record":
        turn["open_quantity_target"] = (field, subject)
        if edit is None:
            start = text.index(source)
            marker = source_anchor(match["marker"], start + match.start("marker"), digest)
            target = source_anchor(source, start, digest)
            edit = {"operation": action, "marker": marker, "target": target}
            turn["edits"] = [item for item in turn.get("edits", []) if item["target"]["span"] != target["span"]]
            turn["edits"].append(edit)
        ids = [claim["id"] for claim in priors]
        edit["challenged_claim_ids"] = ids
        if len(priors) != 1:
            edit.update(status="UNRESOLVED_TARGET" if not priors else "AMBIGUOUS_TARGET",
                        possible_claims=ids, needs_target=True)
            return []
        [prior] = priors
        edit.update(status="PROPOSED_TARGET", prior_claim_ids=ids, prior_source_revision=prior["source_revision"])
        if action == "retract":
            edit["requires"] = "withdraw_evidence"
            return []
        proposed.update(role="revision", metadata={"revision_binding": {"prior_claim_id": prior["id"]}})
    elif priors:
        turn["open_quantity_question"] = f"「{subject}」的「{name}」已有确认记录。需要更正时请说明新值和单位。"
        return []

    raw = (original[edit["marker"]["span"]["end"]:edit["target"]["span"]["end"]] if described
           else match["value"]).strip()
    value = _standalone_quantity(raw, digest)
    if (not value and reference and edit is not None and re.fullmatch(_COUNT, raw)
            and (scalar := _qualified_number(raw)) is not None
            and (prior["unit"] != "ratio" or 0 <= Decimal(scalar) <= 1)):
        # Exact, scoped reference to a single reviewed quantity supplies the omitted unit.
        value = {"anchor": {"source": raw}, "unit": prior["unit"], "period": None,
                 "kind": "scalar", "lower": scalar}
    invalid_outlet_count = OUTLET_COUNT_NAME.fullmatch(name) and (not value or not is_whole_item_count(value))
    month = named_tardiness_month(field, subject)
    invalid_tardiness_days = month and (not value or value["kind"] != "scalar"
                                        or not calendar_tardiness_days(month, value["lower"], value["unit"]))
    if (not value or value["anchor"]["source"] != raw or not value["unit"] or value["period"]
            or value["kind"] == "range" or invalid_outlet_count or invalid_tardiness_days
            or edit is not None and value["unit"] != prior["unit"]):
        if edit is not None:
            edit.update(status="UNRESOLVED_VALUE", needs_value=True)
        if invalid_outlet_count:
            turn["open_quantity_question"] = f"「{subject}」的「{name}」有几个？请填写非负整数，单位为「个」。"
        elif invalid_tardiness_days:
            turn["open_quantity_question"] = f"请填写 {month} 内可成立的整天数，单位为「天」。"
        elif edit is None:
            turn["open_quantity_question"] = f"「{subject}」的「{name}」要记录哪个数值和单位？"
        return []
    turn["open_quantity_target"] = (field, subject)
    if edit is not None:
        edit["requires"] = "confirm_correction"
    return [{**proposed, "value": value["lower"], "unit": value["unit"]}]


def recall_target(text):
    source = text.strip().removesuffix("。").rstrip()
    for pattern in _RECALL:
        if match := pattern.fullmatch(source):
            subject, field = (normalize("NFC", match[key].strip()) for key in ("subject", "field"))
            if _valid_subject(subject) and field and subject not in _REFERENCE:
                return subject, "open_quantity:" + field
    raise ValueError("请用对象名称和属性查询，可用「查前次记录的青榆棚的保温层厚度」。")


_ROUTE_RECALL = re.compile(
    r"(?:查前次记录的|查看上次记录的)(?P<timing>工作日|周末|未注明时段)?"
    r"(?P<all_options>所有方案)?(?:到|去|离)(?P<destination>[\u4e00-\u9fff]{1,12})的步行上限[。？！?]?"
)


def route_recall_target(text):
    match = _ROUTE_RECALL.fullmatch(normalize("NFC", text).strip())
    if match is None:
        return None
    timing = match["timing"]
    return match["destination"], "" if timing == "未注明时段" else timing, bool(match["all_options"])
