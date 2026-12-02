"""Source-bound readback of explicit replacement of a known option."""

from hashlib import sha256
import re
from unicodedata import normalize

from .decision_language import _DECLARED_PAIR, _GUARD_OPENERS, _parts, _specific_option_aliases, _unquote
from .decision_semantics import comparison_modality, scope_reference, source_anchor


_LABEL = r"[\u4e00-\u9fffA-Za-z0-9][\u4e00-\u9fffA-Za-z0-9 _-]{0,99}"
_REPLACEMENT = re.compile(rf"(?:这项|这个方案)?(?:先)?(?:撤掉|移除|撤回)[，,][ ]*改成"
                          rf"(?:「(?P<quoted>{_LABEL})」|(?P<plain>{_LABEL}))[。！!.]?")
_QUALIFIED = re.compile(r"如果|除非|或|是否|可能|不确定|仅供|只供|据说|只在|再说|仅用于|待核实|待确认|"
                        r"还没确认|这只是|(?:同事|朋友|经理|对方)(?:的)?(?:建议|提议|说)|"
                        r"是不是|要不要|行不行|还是|同时|另外|并且|必须|不得|最多|至少|至多|上限|下限|"
                        r"不超过|不低于|不高于|以内|我每周|吗$")
_CHOICE_DECLARATION = re.compile(
    r"(?:(?:我|本人|我们)(?:想|打算|准备)?|(?:想|打算|准备))(?:在|从)[^，,：:]{1,40}?(?:选择|选)一个"
)
_COMPARISON_DECLARATION = re.compile(r"(?:我(?:想|要)?)?比较\s*")
_ILLUSTRATIVE_INTRO = re.compile(r"(?:比如|例如|假设|假定|举例|示例|样例|当时|转述)")


def declared_option_anchors(sentence, start, names, digest):
    """Only a direct declaration of two named alternatives supplies an origin."""
    if len(names) != 2 or comparison_modality(sentence) == "UNKNOWN":
        return []
    if declared := _DECLARED_PAIR.fullmatch(sentence):
        fragments = [(declared[key], declared.start(key)) for key in ("first", "second")]
    else:
        pieces = list(_parts(sentence, "，,"))
        if len(pieces) == 2 and _CHOICE_DECLARATION.fullmatch(pieces[0][0]):
            heading = pieces[0][0]
            if _GUARD_OPENERS.search(heading) or _ILLUSTRATIVE_INTRO.search(heading) or scope_reference(heading):
                return []
            alternatives, offset = pieces[1]
            separator = r"还是|或者|或是"
        elif lead := _COMPARISON_DECLARATION.match(sentence):
            alternatives, offset = sentence[lead.end():], lead.end()
            separator = r"和|与"
        else:
            return []
        parts = re.split(rf"({separator})", alternatives)
        if len(parts) != 3:
            return []
        left, join, right = parts
        fragments = [(left, offset), (right, offset + len(left) + len(join))]
    if tuple(_unquote(item) for item, _ in fragments) != tuple(names):
        return []
    return [source_anchor(name, start + offset + fragment.index(name), digest)
            for name, (fragment, offset) in zip(names, fragments)]


def _valid_anchor(anchor, text, digest):
    start, end = anchor["span"]["start"], anchor["span"]["end"]
    return 0 <= start < end <= len(text) and source_anchor(text[start:end], start, digest) == anchor


def proposed_option_origin(label, turns, texts, raw):
    """Find an exact earlier declaration or explicitly settled replacement."""
    origin = None
    for turn, text in zip(turns, texts):
        previous = turn["raw_turn"]
        if (previous["revision"] >= raw["revision"] or previous["session_instance"] != raw["session_instance"]
                or previous["authority_generation"] != raw["authority_generation"]):
            continue
        digest = previous["raw_sha256"]
        if sha256(text.encode()).hexdigest() != digest:
            continue
        anchors = [anchor for entry in turn.get("option_declarations", ())
                   if _valid_anchor(entry["declaration"], text, digest) for anchor in entry["options"]]
        if turn.get("option_replacement"):
            anchors.append(turn["option_replacement_review"]["new"])
        for anchor in anchors:
            if anchor["source"] == label and _valid_anchor(anchor, text, digest):
                origin = {"anchor": anchor, "source_revision": previous["revision"], "raw_sha256": digest}
    return origin


def option_replacement_candidate(text, options, raw_sha256, *, resolve_origin=None):
    body = text.strip()
    offset = len(text) - len(text.lstrip())
    options = tuple(options)
    matches = [(option, match) for option in options if body.startswith(option["label"])
               and (match := _REPLACEMENT.fullmatch(body[len(option["label"]):]))]
    if len(matches) != 1:
        return None
    (option, match), = matches
    key = "quoted" if match["quoted"] else "plain"
    old, new = option["label"], match[key]
    known = {normalize("NFC", alias).strip() for alias in _specific_option_aliases(item["label"] for item in options)}
    aliases = {normalize("NFC", alias).strip() for alias in _specific_option_aliases((new,))}
    if (aliases & known or not 1 <= len(new) <= 100 or new != new.strip() or _QUALIFIED.search(new)):
        return None
    candidate = {"prior_id": option["id"], "old": source_anchor(old, offset, raw_sha256),
                 "new": source_anchor(new, offset + len(old) + match.start(key), raw_sha256), "authority": "NONE"}
    if option["status"] == "CONFIRMED":
        return candidate
    if option["status"] == "PROVISIONAL" and resolve_origin and (origin := resolve_origin(old)):
        return {**candidate, "prior_status": "PROVISIONAL", "prior_origin": origin}
    return None
