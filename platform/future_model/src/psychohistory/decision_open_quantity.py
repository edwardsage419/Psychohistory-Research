"""User-addressed quantities that have no registered mathematical field."""
from hashlib import sha256
import re
from unicodedata import normalize

from .decision_language import _lexical_candidates
from .decision_quantities import quantity_expression
from .decision_semantics import source_anchor


_NAME = r"[^「」。，！？；：,?!;:\r\n]{1,80}"
_TARGET = rf"「(?P<subject>{_NAME})」的「(?P<field>{_NAME})」"
_VALUE = r"(?P<value>[^。！!？?；;，,\r\n]{1,160})"
_COMMANDS = {
    "record": re.compile(rf"记录{_TARGET}为{_VALUE}"),
    "replace": re.compile(rf"把{_TARGET}(?P<marker>改为|改成){_VALUE}"),
    "retract": re.compile(rf"(?P<marker>撤回){_TARGET}"),
}
_INACTIVE = {"SUPERSEDED", "OBSOLETE", "WITHDRAWN", "DISMISSED"}


def open_quantity_command(text, turn, claims):
    """Resolve only an explicit object and attribute supplied in the user's own turn.

    Return None for other input, [] for a recognized command with no claim,
    or a provisional claim to be reviewed by the existing evidence host.
    """
    source = text.strip().removesuffix("。").rstrip()
    for action, pattern in _COMMANDS.items():
        if match := pattern.fullmatch(source):
            break
    else:
        return None
    subject, name = (normalize("NFC", match[key].strip()) for key in ("subject", "field"))
    if not subject or not name:
        return []
    field = "open_quantity:" + name
    digest = sha256(text.encode("utf-8")).hexdigest()
    priors = [c for c in claims if c["field"] == field and c["subject"] == subject
              and c["status"] not in _INACTIVE and c["confirmed_at"]
              and c.get("metadata", {}).get("channel") == "user_self_report"]
    proposed = {"kind": "fact", "role": "open_quantity", "field": field, "subject": subject, "source": source}
    edit = None
    if action != "record":
        turn["open_quantity_target"] = (field, subject)
        start = text.index(source)
        marker = source_anchor(match["marker"], start + match.start("marker"), digest)
        target = source_anchor(source, start, digest)
        ids = [claim["id"] for claim in priors]
        edit = {"operation": action, "marker": marker, "target": target, "challenged_claim_ids": ids}
        turn["edits"] = [item for item in turn.get("edits", []) if item["target"]["span"] != target["span"]]
        turn["edits"].append(edit)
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

    raw = match["value"].strip()
    value = quantity_expression(raw, 0, _lexical_candidates(raw, digest, compose=True), digest)
    if (not value or value["anchor"]["source"] != raw or not value["unit"]
            or value["period"] or value["kind"] == "range"
            or edit is not None and value["unit"] != prior["unit"]):
        if edit is not None:
            edit.update(status="UNRESOLVED_VALUE", needs_value=True)
        else:
            turn["open_quantity_question"] = f"「{subject}」的「{name}」要记录哪个数值和单位？"
        return []
    turn["open_quantity_target"] = (field, subject)
    if edit is not None:
        edit["requires"] = "confirm_correction"
    return [{**proposed, "value": value["lower"], "unit": value["unit"]}]
