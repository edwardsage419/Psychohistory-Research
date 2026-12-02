"""Descriptive source binding for an explicitly named currency clarification."""

from hashlib import sha256
import re

from .decision_language import _COUNT, _SENTENCE_ENDS, _parts, _qualified_number
from .decision_semantics import source_anchor


_CURRENCY_ONLY = re.compile(
    r"房租(?:与|和|加|及)停车(?:费)?(?:的)?(?:合计|总额)上限(?:的)?币种(?:是|为)(?P<unit>人民币|CNY)[。！!]?"
)
_ORIGINAL = re.compile(rf"房租(?:与|和|加|及)停车(?:费)?(?:合计)?(?P<period>每月|按月)"
                       rf"(?:最多|不超过|必须低于|低于|少于)\s*(?P<value>{_COUNT})")
_QUALIFIER = re.compile(r"^(?:(?:但(?:是)?|不过)\s*)?(?:这(?:个|项|条)?(?:上限|要求|说法)?|该上限)?"
                        r"(?:只(?:到|在|对|适用|用于)|仅(?:到|在|对|适用|用于)|只是(?:个|一个)?(?:例子|假设|示例)|"
                        r"仅供参考|如果|假设|前提是|作废|由(?:房东|室友|同事)提出|"
                        r"(?:是|据)?(?:我(?:的)?)?(?:房东|室友|房主|同事)(?:说|称|希望|建议|提的|的假设|的意见|的建议|有(?:个|一个)建议))")
_CAP_MENTION = re.compile(r"房租(?:与|和|加|及)停车(?:费)?[^。！？?]{0,24}(?:上限|最多|不超过|不得超过|低于)")
_CAP_CHANGE = re.compile(r"上限[^。！？?]{0,20}(?:改|调整|取消|不要了|作废|撤销|撤回|撤了|币种)|"
                         r"(?:取消|撤销|撤回|作废)[^。！？?]{0,22}上限")


def _joint_cap(item):
    return item["hard"] and not item.get("subject") and (
        item["field"] == "rent_parking_max" or _CAP_MENTION.search(item["source"])
    )


def _unresolved_scope(turn):
    if any(len(item.get("possible_targets", ())) != 1 or item.get("outside") for item in turn.get("references", ())):
        return True
    if any(item["operation"] == "retract" and not item.get("prior_claim_ids")
           for item in turn.get("edits", ())):
        return True
    # A report with its own typed object can stand apart from the earlier cap.
    # An unattached attribution can instead describe who proposed that cap.
    return any(relation["kind"] == "attribution" and not any(
        frame.get("concept") and frame["span"] == relation["target"]["span"]
        for frame in turn["frames"]
    ) for relation in turn.get("relations", ()))


def joint_currency_candidate(text, latest, prior_texts, prior_turns, blockers):
    """Link an explicit currency-only statement to a unique live monthly cap."""
    source = _CURRENCY_ONLY.fullmatch(text.strip())
    if source is None or sha256(text.encode()).hexdigest() != latest["raw_sha256"]:
        return None
    # The host's projection returns the live occurrence objects. Equal text
    # and offsets can recur in a new turn after an earlier withdrawal.
    competing = [item for item in blockers if _joint_cap(item)]
    if len(competing) != 1:
        return None
    [active] = competing
    matches = []
    history = list(zip(prior_texts, prior_turns, strict=True))
    sentences = [list(_parts(raw_text, _SENTENCE_ENDS, protect_groups=True)) for raw_text, _ in history]
    qualified = [
        not _CURRENCY_ONLY.fullmatch(raw_text.strip()) and (
            _unresolved_scope(turn) or any(_QUALIFIER.match(clause) for sentence, _ in parts
                                          for clause, _ in _parts(sentence, "，,", protect_groups=True))
        ) for (raw_text, turn), parts in zip(history, sentences, strict=True)
    ]
    for index, (raw_text, turn) in enumerate(history):
        prior = turn["raw_turn"]
        if (any(qualified[index:]) or prior["session_instance"] != latest["session_instance"]
                or prior["authority_generation"] != latest["authority_generation"]
                or sha256(raw_text.encode()).hexdigest() != prior["raw_sha256"]):
            continue
        for item in turn["obligations"]:
            repair = item.get("repair")
            original = item["source"]
            span = item["span"]
            parsed = _ORIGINAL.fullmatch(original)
            inquiry = any(start <= span["start"] < span["end"] <= start + len(sentence)
                          and raw_text[start + len(sentence):].lstrip().startswith(("?", "？"))
                          for sentence, start in sentences[index])
            if (repair and item["hard"] and item["reason"] == "VERIFY_CURRENCY"
                    and repair["field"] == "rent_parking_max" and repair["operator"] in {"<", "<="}
                    and not item["subject"] and not item["condition"] and not item["reference"]
                    and item is active and not inquiry
                    and raw_text[span["start"]:span["end"]] == original and parsed
                    and _qualified_number(parsed["value"]) == repair["value"]):
                digest, start = prior["raw_sha256"], span["start"]
                matches.append((index, {"revision": prior["revision"], "id": item["id"],
                                        "anchor": source_anchor(original, start, digest),
                                        "value_anchor": source_anchor(parsed["value"], start + parsed.start("value"), digest),
                                        "period_anchor": source_anchor(parsed["period"], start + parsed.start("period"), digest),
                                        "value": repair["value"], "operator": repair["operator"]}))
    if len(matches) != 1:
        return None
    [(index, prior)] = matches
    if any(_joint_cap(item) and item["span"]["start"] >= prior["anchor"]["span"]["end"]
           for item in history[index][1]["obligations"]):
        return None
    if any((any(_joint_cap(item) for item in turn["obligations"]) or _CAP_MENTION.search(raw_text)
            or _CAP_CHANGE.search(raw_text)) and not _CURRENCY_ONLY.fullmatch(raw_text.strip())
           for raw_text, turn in history[index + 1:]):
        return None
    offset = len(text) - len(text.lstrip())
    return {"prior": prior, "currency_anchor": source_anchor(source["unit"], offset + source.start("unit"), latest["raw_sha256"]),
            "source_revision": latest["revision"], "unit": "CNY/month", "authority": "NONE"}
