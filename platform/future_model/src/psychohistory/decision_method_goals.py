"""Grounded intent candidates from composable decision goal concepts."""
from hashlib import sha256
import re
import unicodedata

from .decision_language import _GUARD_OPENERS, _parts, _QUOTES, _SENTENCE_ENDS, _SUFFIX_GUARD
from .decision_semantics import scope_reference, source_anchor


GOALS = {
    "判断方案是否违反底线": "c028_interval_feasibility@1.0.0",
    "比较各目标的优势": "pareto@1.0.0",
    "判断权重改变是否影响选择": "weight_sensitivity@1.0.0",
    "比较最坏情景的后悔值": "C029@1.0.0",
    "比较现在行动和等待": "timing_actions@1.0.0",
}

# Concepts are reusable across goals. A signature specifies the roles that must
# co-occur within one request, independent of topic, phrase order and distance.
CONCEPTS = {
    "hard_limit": ("底线", "硬约束", "硬性要求", "最低要求", "上限", "下限"),
    "compliance": ("违反", "越过", "超出", "达标", "满足", "过线", "合格"),
    "multiple_objectives": ("各目标", "各项目标", "多项目标", "多个目标", "多项指标", "各项指标", "多个维度"),
    "tradeoff": ("取舍", "优劣", "优势", "互有长短", "各有长短", "支配"),
    "weight": ("权重", "重视程度", "重要程度"),
    "change": ("变化", "改变", "调整", "变动", "换", "重排", "反转"),
    "ranking": ("选择", "排名", "首选", "排序", "顺序", "优先"),
    "adverse_scenario": ("最坏", "最糟", "极端"),
    "regret": ("后悔", "遗憾", "机会损失"),
    "utility": ("效用", "效益", "价值评分"),
    "interval": ("上下界", "上界和下界", "区间", "范围", "浮动"),
    "act_now": ("现在", "立刻", "立即", "马上", "今天"),
    "defer": ("等待", "等一等", "再等等", "推迟", "延后", "晚点", "等到", "以后再"),
}

SIGNATURES = {
    "c028_interval_feasibility@1.0.0": {"hard_limit", "compliance"},
    "pareto@1.0.0": {"multiple_objectives", "tradeoff"},
    "weight_sensitivity@1.0.0": {"weight", "change", "ranking"},
    "C029@1.0.0": {"adverse_scenario", "regret"},
    "C030@1.0.0": {"adverse_scenario", "regret", "utility", "interval"},
    "timing_actions@1.0.0": {"act_now", "defer"},
}

_ALIASES = {alias: concept for concept, aliases in CONCEPTS.items() for alias in aliases}
_CONCEPT = re.compile("|".join(re.escape(alias) for alias in sorted(_ALIASES, key=lambda alias: (-len(alias), alias))))
_REQUEST = re.compile(r"^(?:我|我们|也|再|还|接下来|请|能不能|能否|可否|帮我|给我|想|要|麻烦|来|先)*"
                      r"(?:看(?:看|一下)?|对比|比较|判断|分析|核算|核对|检查|评估|算(?:算|一下)?|找(?:出|找)?)")
_QUESTION = re.compile(r"^(?:各方案|这几个方案|几个选择|哪(?:些|个|种)|怎样|如何|到底|究竟|要不要|该不该|应该)")
_NEGATED_REQUEST = re.compile(r"不(?:用|必|想|需要|打算|考虑|比较|看)|(?<!要)不要|无须|无需|先别|别(?:看|算|比较)|免得")
_ALTERNATIVE = re.compile(r"^(?:还是|抑或|或是)")
_MODIFIER_LINK = re.compile(r"\s*(?:(?:值|的|在|是|有|估计|可能|大致|大约|为)\s*)*")
_MODIFIER_HEAD = {"interval": "utility"}


def _without_quotes(text):
    """Mask quoted content for discovery while keeping raw offsets stable."""
    endings = []
    result = []
    for char in text:
        if endings and char == endings[-1]:
            endings.pop()
            result.append(" ")
            continue
        if char in _QUOTES or char in '"`':
            endings.append(_QUOTES.get(char, char))
        result.append(" " if endings else char)
    return "".join(result)


def concept_mentions(clause):
    """Yield distinct concept evidence, retaining the first exact source occurrence."""
    seen = set()
    previous_concept = None
    previous_end = 0
    for match in _CONCEPT.finditer(clause):
        concept = _ALIASES[match[0]]
        required_head = _MODIFIER_HEAD.get(concept)
        linked = required_head is None or (previous_concept == required_head and
                                           _MODIFIER_LINK.fullmatch(clause[previous_end:match.start()]))
        previous_concept, previous_end = concept, match.end()
        if concept in seen or not linked:
            continue
        seen.add(concept)
        yield concept, match


def matching_methods(concepts):
    matches = {key: signature for key, signature in SIGNATURES.items() if signature <= concepts}
    # A more specific contract takes precedence when it uses every role of
    # another contract and additionally requires a narrower input type.
    return [key for key, signature in matches.items() if not any(signature < other for other in matches.values())]


def _request_clauses(sentence):
    clauses = []
    for clause, offset in _parts(sentence, ",，"):
        if clauses and _ALTERNATIVE.match(clause):
            _, begin = clauses.pop()
            clauses.append((sentence[begin:offset + len(clause)], begin))
        else:
            clauses.append((clause, offset))
    return clauses


def method_goals(text, semantic=None):
    """Discover method intents for local preparation, with no execution authority."""
    digest = sha256(text.encode("utf-8")).hexdigest()
    protected = [relation[key]["span"] for relation in (semantic or {}).get("relations", ())
                 if relation["kind"] in {"condition", "attribution"}
                 for key in ("guard", "target") if key in relation]
    result = {}
    for sentence, start in _parts(_without_quotes(text), _SENTENCE_ENDS):
        if _GUARD_OPENERS.search(sentence) or _SUFFIX_GUARD.search(sentence) or scope_reference(sentence):
            continue
        for clause, offset in _request_clauses(sentence):
            begin = start + offset
            end = begin + len(clause)
            if (_NEGATED_REQUEST.search(clause)
                    or any(begin < span["end"] and span["start"] < end for span in protected)):
                continue
            exact = GOALS.get(unicodedata.normalize("NFKC", clause))
            if not (exact or _REQUEST.match(clause) or _QUESTION.match(clause)):
                continue
            mentions = dict(concept_mentions(clause))
            methods = (exact,) if exact else matching_methods(mentions.keys())
            for method in methods:
                result.setdefault(method, {
                    "basis": "DIRECT_GOAL" if exact else "COMPOSED_GOAL",
                    "goal": source_anchor(text[begin:end], begin, digest),
                    "concepts": [
                        {"concept": concept, **source_anchor(match[0], begin + match.start(), digest)}
                        for concept, match in mentions.items() if concept in SIGNATURES[method]
                    ],
                })
    return result
