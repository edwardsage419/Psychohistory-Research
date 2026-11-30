"""Source-bound readback of explicit replacement of a confirmed option."""

import re
from unicodedata import normalize

from .decision_language import _specific_option_aliases
from .decision_semantics import source_anchor


_LABEL = r"[\u4e00-\u9fffA-Za-z0-9][\u4e00-\u9fffA-Za-z0-9 _-]{0,99}"
_REPLACEMENT = re.compile(rf"(?:这项|这个方案)?(?:先)?(?:撤掉|移除|撤回)[，,][ ]*改成"
                          rf"(?:「(?P<quoted>{_LABEL})」|(?P<plain>{_LABEL}))[。！!.]?")
_QUALIFIED = re.compile(r"如果|除非|或|是否|可能|不确定|仅供|只供|据说|只在|再说|仅用于|待核实|待确认|"
                        r"还没确认|这只是|(?:同事|朋友|经理|对方)(?:的)?(?:建议|提议|说)|"
                        r"是不是|要不要|行不行|还是|同时|另外|并且|必须|不得|最多|至少|至多|上限|下限|"
                        r"不超过|不低于|不高于|以内|我每周|吗$")


def option_replacement_candidate(text, options, raw_sha256):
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
    if (option["status"] != "CONFIRMED" or aliases & known or not 1 <= len(new) <= 100
            or new != new.strip() or _QUALIFIED.search(new)):
        return None
    return {"prior_id": option["id"], "old": source_anchor(old, offset, raw_sha256),
            "new": source_anchor(new, offset + len(old) + match.start(key), raw_sha256), "authority": "NONE"}
