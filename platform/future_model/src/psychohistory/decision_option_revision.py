"""Source-bound readback of explicit replacement of a confirmed option."""

import re
from unicodedata import normalize

from .decision_semantics import source_anchor


_REPLACEMENT = re.compile(r"(?:这项|这个方案)?(?:先)?(?:撤掉|移除|撤回)[，,]\s*改成"
                          r"(?:「(?P<quoted>[^」]+)」|(?P<plain>[^，,。！？!?；;「」]+))[。！!]?")
_QUALIFIED = re.compile(r"如果|除非|或|是否|可能|不确定|仅供|据说|只在|再说|仅用于|待核实|待确认|[？?]|吗$")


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
    known = {normalize("NFC", item["label"]).strip() for item in options}
    if (option["status"] != "CONFIRMED" or normalize("NFC", new) in known or not 1 <= len(new) <= 100
            or new != new.strip() or _QUALIFIED.search(new)):
        return None
    return {"prior_id": option["id"], "old": source_anchor(old, offset, raw_sha256),
            "new": source_anchor(new, offset + len(old) + match.start(key), raw_sha256), "authority": "NONE"}
