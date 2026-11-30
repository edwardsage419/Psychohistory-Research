"""Bind an explicit qualitative softening to a unique raw obligation."""

from hashlib import sha256
import re

from .decision_language import _SENTENCE_ENDS, _parts
from .decision_semantics import source_anchor


HALF_DAY_GOAL_FIELD = "weekly_half_day_preference"
HALF_DAY_GOAL_SUBJECT = "每周保留半天"
HALF_DAY_GOAL_SCOPE = "qualitative-weekly-half-day"
_ORIGINAL = re.compile(r"(?:我想把周末空出来陪家人[，,]\s*)?(?P<bound>每周至少(?:保留|留出)半天)")
_GOAL_PHRASE = r"(?P<phrase>(?P<target>半天)这项(?:只是我希望做到的目标|只作为我的目标))"
_SOFTEN = re.compile(_GOAL_PHRASE + r"[，,](?:不作为强制条件了|不再作为硬条件)[。！!]?")
_NON_BINDING_REQUEST = re.compile(_GOAL_PHRASE + r"[，,；;。\s]+不(?:再)?作为(?:强制条件|硬条件)")
_DEPENDENT = re.compile(
    r"^(?:(?:这(?:个|项|条)?|该)(?:要求|条件|安排)?\s*)?(?:只在|只限|只适用|只给|仅在|仅限|"
    r"前提是|条件是|除非|只有|仅当|[^，,]{1,16}为前提|"
    r"只是(?:一个|一条)?(?:建议|示例|例子|假设)|仅供参考|不适用|放在.{1,20}里|"
    r"(?:仅|只)?(?:工作日|周末)(?:不用|除外|可用|才|只)|[^，,]{1,16}除外|"
    r"(?:按|据).{1,12}(?:建议|提议|要求)|[^，,]{1,12}的(?:建议|提议|要求)(?:如下|是)|"
    r"(?:同事|朋友|教练|经理|主管|对方)(?:说|建议|提议|要求))"
)


def softening_request_phrases(text):
    """Keep a possible amendment out of the ordinary global-goal ledger path."""
    return tuple(match["phrase"] for match in _NON_BINDING_REQUEST.finditer(text))


def obligation_softening_candidate(text, raw, prior_turns, prior_texts, blockers):
    """Locate one live, unqualified source under the same session authority."""
    trimmed = text.strip()
    replacement = _SOFTEN.fullmatch(trimmed)
    if replacement is None or sha256(text.encode()).hexdigest() != raw["raw_sha256"]:
        return None
    active = {(item["source"], item["id"]) for item in blockers}
    settled = {(item["prior"]["revision"], item["prior"]["id"]) for turn in prior_turns
               if (item := turn.get("softened_obligation"))}
    matches = []
    history = list(zip(prior_texts, prior_turns, strict=True))
    sentences = [list(_parts(prior_text, _SENTENCE_ENDS, protect_groups=True)) for prior_text, _ in history]
    dependent = [any(_DEPENDENT.match(sentence) for sentence, _ in parts) for parts in sentences]
    competing = ["半天" in prior_text and _SOFTEN.fullmatch(prior_text.strip()) is None for prior_text, _ in history]
    for index, (prior_text, turn) in enumerate(history):
        prior = turn["raw_turn"]
        if (any(dependent[index:]) or prior_text.count("半天") != 1
                or sha256(prior_text.encode()).hexdigest() != prior["raw_sha256"]
                or prior["session_instance"] != raw["session_instance"]
                or prior["authority_generation"] != raw["authority_generation"]):
            continue
        stated = {(start + match.start("bound"), start + match.end("bound"))
                  for sentence, start in sentences[index]
                  if (match := _ORIGINAL.fullmatch(sentence))
                  and prior_text[start + len(sentence):start + len(sentence) + 1] not in {"？", "?"}}
        for item in turn["obligations"]:
            source, span = item["source"], item["span"]
            if (item["hard"] and item["field"] == "constraint" and not item["subject"] and not item["condition"]
                    and (span["start"], span["end"]) in stated and (source, item["id"]) in active
                    and (prior["revision"], item["id"]) not in settled
                    and prior_text[span["start"]:span["end"]] == source):
                matches.append((index, {"revision": prior["revision"], "id": item["id"], "source": source, "span": span}))
    if len(matches) != 1:
        return None
    [(index, prior)] = matches
    if any(competing[index + 1:]):
        return None
    offset = len(text) - len(text.lstrip())
    return {"prior": prior, "target": source_anchor(replacement["target"], offset, raw["raw_sha256"]),
            "source_revision": raw["revision"], "meaning": "qualitative_goal", "authority": "NONE"}
