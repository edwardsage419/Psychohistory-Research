"""Bounded Chinese-language extraction for user-reviewable decision proposals."""

import re
import unicodedata
from collections.abc import Iterable
from decimal import Decimal
from hashlib import sha256
from typing import NamedTuple

from .decision_quantities import POSTFIX_QUANTITY_BOUND, RANGE_CONNECTOR, currency_unit, quantity_edges
from .decision_semantics import (
    ABSOLUTE_NEGATION, BOUND_FIELDS, CLARIFICATIONS, CNY, COMPARATORS, COUNTERFACTUAL_CUE,
    ELSE_MARKERS, EXACT_COMPARATORS, MONTH, NIGHT, NON_CNY, NON_MONTHLY,
    NUMERIC_BOUND_FIELDS, PARKING, RENT, REPORTED, REPORTING_CUES, SEMANTIC_VERSION,
    blocking_obligations, bound_operator, comparison, comparison_modality, documentary_header, external_attribution, has_prohibition,
    income_basis, inquiry_modal, is_joint, monetary_scope, occurrence, scope_reference, source_anchor,
)


_DOMAIN_CUES = {
    "career": r"工作|岗位|职业|跳槽|转行|辞职|留任|升职|入职|面试|工资|薪资|薪水|月薪|到岗|offer",
    "housing": r"租房|续租|租约|退租|房租|住房|买房|房子|房源|房东|合租|月租",
    "learning": r"学习|课程|培训|学业|自学|升学|学费|考研|报名|学校",
    "moving": r"搬家|搬去|搬迁|搬到|迁居|迁往|异地|跨城",
    "budget": r"财务|花钱|开支|支出|预算|存款|储蓄|现金流|贷款|攒钱|还债",
    "life": r"生活|家庭|关系|作息|习惯|日常|健康|休息|陪伴|和伴侣",
    "risk": r"风险|不确定|赌一把|保险|投资|理财|亏损|暴露|损失",
}
_SPECIFIC_DOMAINS = {"career", "housing", "learning", "moving"}
_OPTION_HINT = r"比较|纠结|犹豫|权衡|打算|考虑|该不该|该选|我该|要不要|选哪个|哪个好|可选|备选|选项|两个方案"
_OPTION_ACTION = (
    r"留下|继续|换|离开|留在|去|搬|租|买|报名|自学|学|读|接受|拒绝|找|选择|保持|"
    r"等待|跳槽|续约|辞职|留任|续租|在职|全职|兼职|读研|现状|远程|在家|转行"
)
_CHOICE_START = re.compile(
    r"^(?:请问|一开始|我现在|现在我|最近我|我在想|我在|我想|我该不该|我应该|我该|我想要不要|"
    r"要不要|究竟|到底|是选|该选|应该|纠结要不要|纠结|犹豫|正在考虑|考虑|比较一下|比较|权衡|想知道|有点|"
    r"备选(?:是|有)?|可选(?:是|有)?|选项(?:是|有)?|要不|到底是|是)(?:\s*)"
)
_SENTENCE_ENDS = "。！？!?；;\n"
_QUOTES = dict(zip("“‘「『", "”’」』", strict=True))
_GROUPS = dict(zip("(（[［【", ")）]］】", strict=True))
_SELF_RESET = re.compile(r"^(?:(?:但(?:是)?|而|不过)\s*)?(?:我(?:本人|自己|的|不|只|必须|预算|从不)|本人)")
_REPORT_RESET = re.compile(r"^(?:(?:但(?:是)?|而|不过)\s*(?:我|本人)|我(?:本人|自己)|本人)")
_REPORT_HEAD = r"(?P<actor>[^\W\d_](?:[^\W\d_]|[· \t]){0,23}?)\s*(?P<verb>{verbs})\s*(?P<colon>[:：])?"
_REPORT_COMPLEMENT = re.compile(_REPORT_HEAD.replace("{verbs}", "提到|提及|指出|提醒"))
_REPORT_CONTINUATION = re.compile(_REPORT_HEAD.replace("{verbs}", "|".join(sorted(REPORTING_CUES))))
_REPORT_ADJUNCT = (r"[昨今前后明]天|[昨今明]晚|[上下这那每前本]次|[此之先以]前|[早晚]上|[上中下]午|"
                   r"方才|刚才|刚刚|当时|稍后|已经|明确|单独|这里|另外|再次")
_REPORT_PREFIX = re.compile(rf"(?:(?:{_REPORT_ADJUNCT}|不过|但是|但|而且|并且|同时)\s*)*")
_REPORT_SUFFIX = re.compile(rf"\s*(?:{_REPORT_ADJUNCT})+$")
_REPORT_SELF_CONTRAST = re.compile(r"(?:但(?:是)?|而|不过)\s*(?=我|本人)")
_REPORT_SELF_DECLARATION = re.compile(r"^(?:我们|我|本人)(?:要求|确认|决定|希望|坚持|规定|接受)")
_DOCUMENT_SELF_ADOPTION = re.compile(
    r"^(?:(?:但(?:是)?|而|不过)\s*)?(?:我们|我(?:本人|自己)?|本人)\s*(?:明确|正式|实际)?\s*"
    r"(?:要求|决定|希望|坚持|规定|接受|采用|採用|采纳|採納|的实际预算)"
)
_DOCUMENT_ADOPTION_REF = re.compile(r"(?:这|那|该|此)(?:一)?(?:条|项)(?:要求|规定|限制|约束|底线|上限)?")
_READBACK_ONLY = re.compile(r"^(?:先|再|重新)?\s*(?:核实|核對|核对|查明|查看|了解|验证|确认|引用|复述)|"
                            r"(?:文件|清单|记录|报告)(?:上|里|中)?(?:载明|注明|写着|写的)|是否|能否")
_OWN_SPEAKERS = {"我", "我们", "本人", "我方", "我自己", "我们自己", "我本人"}
_ASCII_LABEL = r"[A-Za-zＡ-Ｚａ-ｚ][0-9０-９]{0,3}(?![A-Za-zＡ-Ｚａ-ｚ0-9０-９])"
_HAN_LABEL = r"[甲乙丙丁戊己庚辛]"
_LABEL_ROLE = r"方案|选项|岗位|工作|课程|培训|项目|房源|房子|公寓|计划|[Oo]ffer"
_LABEL = rf"(?:(?:{_LABEL_ROLE})\s*(?:{_ASCII_LABEL}|{_HAN_LABEL}|[一二三四五六七八九十0-9０-９]{{1,3}})|{_ASCII_LABEL}|{_HAN_LABEL})"
_LABELED_CLAUSE = re.compile(r"^\s*(?P<label>[^：:\s，,]{1,30})\s*(?P<separator>[:：])\s*")
_NON_OPTION_LABEL = re.compile(r"预算|目标|偏好|限制|底线|约束|截止|时间|费用|成本|学费|租金|收入|工资|薪资|希望|备注|问题|^(?:我|我的|本次)$")
_OPTION_DECLARATION = re.compile(rf"^(?P<label>{_LABEL})(?:\s*)(?:是|为|[:：])(?=\S)")

_DIGIT_CHARS = "零〇一二两俩三四五六七八九壹贰叁肆伍陆柒捌玖"
_DECIMAL_DIGITS = "0-9０-９"
_NUMERAL = rf"[{_DECIMAL_DIGITS}{_DIGIT_CHARS}]"
_POSITIONAL_DIGIT = rf"[{_DECIMAL_DIGITS}{_DIGIT_CHARS}十百千万亿拾佰仟萬億]"
_COUNT = (
    rf"(?:(?:[{_DECIMAL_DIGITS}]{{1,3}}(?:[,，][{_DECIMAL_DIGITS}]{{3}})+(?:[.．][{_DECIMAL_DIGITS}]+)?"
    rf"|[{_DECIMAL_DIGITS}{_DIGIT_CHARS}十百千万亿拾佰仟萬億]+(?:[.．点]{_NUMERAL}+)?)"
    r"(?:[kKｋＫwWｗＷ万萬亿億])?|(?:一|1|１)?个半|半)"
)
_HALF_INTEGER = rf"{_POSITIONAL_DIGIT}+"
_COMPOSED_COUNT = rf"(?:{_HALF_INTEGER}个半|{_HALF_INTEGER}(?=千[米克])|{_COUNT})"
_RANGE = re.compile(rf"{_COUNT}\s*(?:到|至|[-~～—－])\s*(?:{_COUNT})")
_UPPER_STRICT = r"(?<!不)(?:少于|低于|小于|不足|不到)|(?<![=<])<(?![=])|＜"
_LOWER_STRICT = r"(?<!不)(?:高于|大于|多于|超过)|(?<![=>])>(?![=])|＞"
_UPPER = (
    r"最多|至多|顶多|不超过|不能超过|不可超过|不得超过|不多于|不高于|不大于|"
    r"只能|上限|封顶|控制在|<=|≤"
)
_LOWER = r"至少|最少|最低|不低于|不能低于|不得低于|不小于|起码|下限|底线|>=|≥"
_HEDGE = r"可能|大概|大约|估计|大致|大抵|左右|上下|也许|听说|好像|不知道|不确定|未核实|尚未确认|未必|未定|暂不清楚|我猜|看起来|是否"
_PREVIOUS = r"原来|之前|过去|原先|以前|此前|曾经|本来"
_REVISION = r"改为|改成|换成|改到|提高到|提升到|上调到|降到|下调到|调整为|调整到|放宽到|收紧到|更正为|修正为|更新为"
_SHORT_GUARD = r"如(?=有|无|能|获|未|没|需|遇|要|经)"
_CONDITION = rf"(?:^|[，,]|若是|只要|先看)(?:\s*我?\s*)?(?:如果|如果说|假如|假设|除非|若|只要|一旦|万一|要是|只有|前提是|{_SHORT_GUARD})"
_CONDITION_PREFIX = rf"^(?:如果说|如果|假如|假设|除非|若是|若|只要|一旦|万一|要是|只有|前提是|{_SHORT_GUARD}|否则|那么|则|但是|但)"
_CORRECTION = r"^(?:我)?(?:不是说|不是|并非)(?=.{0,60}(?:预算|上限|最多|至少|下限|每周|底线))"
_REPLACEMENT = r"^(?:而是|实际是|应当是|应该是|准确来说是|是)"
_WEEK = r"每\s*(?:个\s*)?(?:周|星期|礼拜)|一\s*(?:周|星期|礼拜)|周\s*(?:内|均)|[/／]\s*(?:周|星期|礼拜)"
_ONSITE = r"到岗|到办公室|去办公室|来办公室|坐班|驻场|到公司|去公司|到现场|去现场|线下办公|到单位|去单位|现场上班|线下上班|到店|去门店"
_MOVE = r"搬家|搬迁|异地搬迁|跨城搬迁|搬到|搬去|迁居|迁往|搬(?=\s*$)"
_MOVING_OBJECT = r"桌子|办公桌|椅子|冰箱|家具|箱子|器材|设备|货物|物品|工位"
_COST = (
    r"总预算|预算|总价|总费用|费用|花费|花销|花掉|支出|开支|花\s*(?=[零〇\d一二两三四五六七八九十百千万亿])|"
    r"成本|学费|报名费|租金|房租|月租|价格|价钱|支付|动用|收费|报价|维修费"
)
_INCOME = (
    r"每月(?:的)?(?:税后)?(?:收入|工资|薪资|到手)|月薪|月收入|月工资|每个月(?:收入|工资|到手)|月到手|月税后|一月到手|"
    r"(?:收入|工资|薪资)(?:是|为|按|大概|大约|税后|到手|估计|\s)*(?:每月|每个月|一月|每个自然月)"
)
_MONEY_MARK = r"元|块钱?|人民币|RMB|CNY|[¥￥]|[kKＫｋwWｗＷ千万萬亿億]"
_CNY_PERIOD = r"月租|月房租|每月|每个月|按月|[/／]\s*月"
_DAY = r"(?:个\s*)?天|日"
_HOUR = r"(?:个\s*)?(?:小时|钟头)|时(?!间|候)"

_MOVE_ALLOWED = re.compile(
    rf"(?P<flag>不能接受|不能|不可以|没法|无法|不允许|不会考虑|不能考虑|不接受|不可|能接受|"
    rf"可以考虑|可以|能够|能|愿意|接受)\s*(?:再\s*)?(?:因为工作\s*)?(?:要\s*)?(?:离开本地\s*)?(?:异地\s*)?(?:{_MOVE})"
)
_MOVE_REQUIRED = re.compile(
    rf"(?P<flag>不需要|不用|不必|无需|不要求|免于|必须|有必要|要|需要|要求|得|需)\s*(?:我\s*)?(?:{_MOVE})"
)
_NO_HARD_MOVE = re.compile(r"不是(?:说|真的|完全|绝对|也|我|我们)?\s*(?:不|没|无)|不一定(?:非)?要|未必|并非(?:要|必须|需要|不能|不可以)|不用说")
_RELUCTANT_MOVE = re.compile(
    rf"(?:不愿意|不想|不太(?:能|能够|可以|愿意)|不怎么(?:能|愿意)|难以接受|很难接受|不方便)\s*(?:{_MOVE})"
)
_NO_ASSERTION = re.compile(r"^(?:不知道|不清楚|尚不清楚|未确认|无法确定|还没想好|先不定|没定|不确定|暂时不清楚)[。！!\s]*$")
_GOAL = re.compile(r"(?:我(?:的)?)?(?:目标(?:是|为)?|想达到|想实现|希望实现|希望能够|我希望|想要(?:实现|达到))\s*[:：]?\s*(?P<value>.+)")
_PREF = re.compile(
    r"(?:我)?(?:最看重|比较看重|更看重|看重|更重视|更在意|比较在意|更关心|更倾向于|倾向于|偏好|"
    r"优先考虑|最重要的是|更希望|更喜欢|不喜欢|不想|优先是|排在前面的是)\s*[:：]?\s*(?P<value>.+)"
)
_DATE = (
    rf"(?:[{_DECIMAL_DIGITS}]{{2,4}}年\s*)?{_COUNT}月\s*{_COUNT}[日号]"
    rf"|(?:这个|下个|上个|本|这|下|上)?(?:星期|礼拜|周)[一二三四五六日天末{_DECIMAL_DIGITS}]"
    rf"|今天|明天|后天|本月底|这个月底|下月底|月底|月末|年底|年末|月初|下周|本周|这周|本月|下月"
    rf"|{_COUNT}(?:天|周|个月|月|小时)(?=\s*内)"
)
_DEADLINE = re.compile(
    rf"(?P<date>{_DATE})(?P<edge>\s*(?:之前|以前|前|为止|截止|当天|到期|内|之前完成))?"
)
_DEADLINE_CONTEXT = r"决定|决策|答复|回复|签约|确认|截止|到期|报名|提交|选定|作出选择|给答复"
_OPEN_DEADLINE = re.compile(r"没有固定(?:的)?(?:期限|截止日?|截止时间)|无固定(?:期限|截止日?|截止时间)|没有明确(?:的)?截止(?:日期|日|时间)?")

_UNITS = {
    "onsite_max": "days/week", "onsite": "days/week",
    "hours_max": "hours/week", "hours": "hours/week",
    "cost_max": "yuan", "cost": "yuan",
    "income_min": "yuan/month", "income": "yuan/month",
    "onsite_min": "days/week", "hours_min": "hours/week",
    "cost_min": "yuan", "income_max": "yuan/month",
}
_BOUND_DIRECTION = {
    "onsite": ("onsite_min", "onsite_max"),
    "hours": ("hours_min", "hours_max"),
    "cost": ("cost_min", "cost_max"),
    "income": ("income_min", "income_max"),
}
_BOUNDED_BASE = {field: base for base, fields in _BOUND_DIRECTION.items() for field in fields}
_BOOLEAN_FIELDS = {"move_allowed", "move_required"}
_NARRATIVE_FIELDS = {"goal", "preference", "deadline"}
_MEASUREMENT_FIELDS = {"onsite", "hours", "cost", "income", "move_required"}
_CHINESE_DIGITS = str.maketrans("零〇一二两俩三四五六七八九壹贰叁肆伍陆柒捌玖", "0012223456789123456789")
_FINANCIAL_UNITS = str.maketrans("拾佰仟萬億", "十百千万亿")
_READING_COLLOQUIAL = re.compile(
    rf"^[{_DECIMAL_DIGITS}{_DIGIT_CHARS}十百千万亿拾佰仟萬億]*[百千万亿佰仟萬億][1-9１-９{_DIGIT_CHARS[2:]}]$"
)
_ADJACENT_HAN_DIGITS = re.compile(rf"[{_DIGIT_CHARS[2:]}]{{2}}")
_DECIMAL_POINT = re.compile(r"[.．点]")
_SCALED_DECIMAL = re.compile(r"(?P<whole>[0-9十百千万亿]+)\.(?P<fraction>[0-9]+)(?P<scale>[十百千万亿]?)")
_SCALE_EXPONENT = {"": 0, "十": 1, "百": 2, "千": 3, "万": 4, "亿": 8}
_DECIMAL_CHAIN = re.compile(rf"(?<!{_POSITIONAL_DIGIT}){_HALF_INTEGER}(?:{_DECIMAL_POINT.pattern}{_NUMERAL}*)+")
_POSITIONAL_SECTION = r"(?:[1-9][0-9]*|(?=[0-9十百千]*[十百千])(?:[1-9]千)?(?:0?[1-9]百)?(?:0?[1-9]十|十)?(?:0?[1-9])?)"
_POSITIONAL_WHOLE = re.compile(
    rf"(?:{_POSITIONAL_SECTION}亿)?(?:(?:0(?=[1-9]))?{_POSITIONAL_SECTION}万)?"
    rf"(?:(?:0(?=[1-9]))?{_POSITIONAL_SECTION})?"
)
_MALFORMED_QUANTITY = re.compile(
    rf"[{_DECIMAL_DIGITS}][eEｅＥ][+＋−-]?[{_DECIMAL_DIGITS}]"
    rf"|[{_DECIMAL_DIGITS}][,，](?![{_DECIMAL_DIGITS}]{{3}}(?![{_DECIMAL_DIGITS}]))[{_DECIMAL_DIGITS}]"
    rf"|[{_DECIMAL_DIGITS}](?:[kKｋＫwWｗＷ][{_DECIMAL_DIGITS}]|[ \t]+[{_DECIMAL_DIGITS}])"
)
_FIXED_HORIZON = re.compile(
    rf"(?:本|这|上|下)(?:个)?(?:周|星期|礼拜|月|季度|年)|今(?:天|年)|明(?:天|年)|后天|昨天|去年|"
    rf"(?:未来|接下来|过去|往后)\s*{_COUNT}\s*(?:天|周|个?月|季度|年)|"
    rf"(?:[{_DECIMAL_DIGITS}]{{2,4}}年\s*)?{_COUNT}月\s*{_COUNT}[日号]"
)
_MAX_QUANTITY = Decimal("100000000000")


def _numeric_integer(token: str) -> int:
    if token.isascii() and token.isdecimal():
        return int(token)
    for symbol, scale in (("亿", 100_000_000), ("万", 10_000)):
        if symbol not in token:
            continue
        head, tail = token.split(symbol, 1)
        if symbol in tail:
            raise ValueError("repeated decimal unit")
        remainder = _numeric_integer(tail) if tail else 0
        if len(tail) == 1 and tail.isdecimal() and tail != "0":
            remainder *= scale // 10
        return (_numeric_integer(head) if head else 1) * scale + remainder
    total, previous_scale = 0, None
    buffer = ""
    for digit in token:
        if digit.isascii() and digit.isdecimal():
            buffer += digit
            continue
        scale = {"千": 1000, "百": 100, "十": 10}.get(digit)
        if not scale or (previous_scale is not None and scale >= previous_scale):
            raise ValueError("invalid decimal unit")
        total += (int(buffer) if buffer else 1) * scale
        previous_scale, buffer = scale, ""
    if buffer:
        tail = int(buffer)
        if len(buffer) == 1 and previous_scale and previous_scale > 10:
            tail *= previous_scale // 10
        total += tail
    return total


def _number(token: str) -> str | None:
    normalized = unicodedata.normalize("NFKC", token).lower()
    if normalized in {"半", "个半"}:
        return "0.5"
    if normalized in {"一个半", "1个半"}:
        return "1.5"
    decimal_parts = _DECIMAL_POINT.split(normalized, maxsplit=1)
    if len(decimal_parts) == 2 and re.search(r"[两俩]", decimal_parts[1]):
        return None
    normalized = normalized.translate(_CHINESE_DIGITS).translate(_FINANCIAL_UNITS)
    normalized = normalized.replace(",", "").replace("点", ".")
    if not normalized or len(normalized) > 28:
        return None
    if normalized[-1] in "kw":
        normalized = normalized[:-1] + {"k": "千", "w": "万"}[normalized[-1]]
    try:
        match = re.fullmatch(r"(\d+(?:\.\d+)?)([十百千万亿]?)", normalized)
        if match:
            exponent = _SCALE_EXPONENT[match[2]]
            value = Decimal(f"{match[1]}e{exponent}")
        elif parts := _SCALED_DECIMAL.fullmatch(normalized):
            integer, scale = parts["whole"], parts["scale"]
            if (integer.startswith("0") or not _POSITIONAL_WHOLE.fullmatch(integer)
                    or scale and ("万" in integer or "亿" in integer)):
                return None
            whole = _numeric_integer(integer)
            value = Decimal(f"{whole}.{parts['fraction']}e{_SCALE_EXPONENT[scale]}")
        else:
            value = Decimal(_numeric_integer(normalized))
    except (ArithmeticError, ValueError):
        return None
    if value > 10**12:
        return None
    result = format(value, "f")
    return result.rstrip("0").rstrip(".") if "." in result else result


def _qualified_number(token: str) -> str | None:
    whole = _DECIMAL_POINT.split(token, maxsplit=1)[0]
    if _READING_COLLOQUIAL.fullmatch(whole) or _ADJACENT_HAN_DIGITS.search(whole):
        return None
    value = _number(token)
    if value is None:
        return None
    return value if is_projectable_quantity(Decimal(value)) else None


def is_projectable_quantity(number: Decimal) -> bool:
    if not number.is_finite() or not 0 <= number <= _MAX_QUANTITY:
        return False
    _, digits, exponent = number.as_tuple()
    return exponent >= -8 and len(digits) <= 18


def quantity_scope_issue(text: str, *, one_time=False) -> str | None:
    if _FIXED_HORIZON.search(text) or (one_time and re.search(rf"{MONTH}|{NON_MONTHLY}|{_WEEK}", text)):
        return "VERIFY_PERIOD"
    if (_MALFORMED_QUANTITY.search(text) or next(_malformed_decimal_spans(text), None) or _RANGE.search(text)
            or re.search(rf"[-−﹣－负]\s*{_COUNT}|{_COUNT}\s*[%％]|百分之", text)
            or any(_qualified_number(match[0]) is None for match in re.finditer(_COUNT, text))):
        return "VERIFY_NUMBER"
    return None


def _parts(text: str, delimiters: str, *, protect_groups=False):
    """Split source spans while keeping quoted text and thousands separators intact."""
    start = 0
    quote_ends = []
    group_ends = []
    for pos, char in enumerate(text):
        closed = False
        single_quote = protect_groups and char == "'"
        within_word = (single_quote and 0 < pos < len(text) - 1
                       and all(neighbor.isascii() and neighbor.isalnum() for neighbor in (text[pos - 1], text[pos + 1])))
        if quote_ends and char == quote_ends[-1] and not within_word:
            quote_ends.pop()
            closed = True
        elif char in _QUOTES or char == '"' or single_quote and not within_word:
            quote_ends.append(_QUOTES.get(char, char))
        if quote_ends:
            continue
        if protect_groups:
            if group_ends and char == group_ends[-1]:
                group_ends.pop()
            elif char in _GROUPS:
                group_ends.append(_GROUPS[char])
            if group_ends:
                continue
        ascii_period = (delimiters == _SENTENCE_ENDS and char == "." and pos > 0
                        and re.fullmatch(rf"{_POSITIONAL_DIGIT}|点", text[pos - 1]) is None
                        and ("\u4e00" <= text[pos - 1] <= "\u9fff"
                             or pos >= start + 2 and text[pos - 2:pos].isascii() and text[pos - 2:pos].isalpha())
                        and (pos + 1 == len(text) or text[pos + 1].isspace() or "\u4e00" <= text[pos + 1] <= "\u9fff"))
        if closed and delimiters == _SENTENCE_ENDS and pos and text[pos - 1] in delimiters and (
            _SELF_RESET.match(text[pos + 1:].lstrip())
        ):
            end = pos + 1
        elif ((char not in delimiters and not ascii_period) or char in ",，" and 0 < pos < len(text) - 1
              and text[pos - 1].isdecimal() and text[pos + 1].isdecimal()):
            continue
        else:
            end = pos
        fragment = text[start:end]
        if fragment.strip():
            yield fragment.strip(), start + len(fragment) - len(fragment.lstrip())
        start = pos + 1
    fragment = text[start:]
    if fragment.strip():
        yield fragment.strip(), start + len(fragment) - len(fragment.lstrip())


def _clauses(sentence: str) -> list[str]:
    return [clause for clause, _ in _parts(sentence, ",，")]


def single_sentence_clauses(text, *, documentary=False):
    sentences = list(_parts(text, _SENTENCE_ENDS, protect_groups=True))
    if len(sentences) != 1:
        return []
    [(sentence, offset)] = sentences
    clauses = (_documentary_clauses(sentence, protect_groups=True) if documentary
               else _parts(sentence, "，,", protect_groups=True))
    return [(clause, offset + start) for clause, start in clauses]


def _reported_complements(text, documentary_sources=None):
    """Track the exact speaker through clauses in a report or introduced paragraph."""
    clauses = ((clause, base + pos) for sentence, base in _parts(text, _SENTENCE_ENDS, protect_groups=True)
               for clause, pos in (_documentary_clauses(sentence, protect_groups=True) if documentary_sources
                                   else _parts(sentence, ",，", protect_groups=True)))
    speakers = {}
    speaker = None
    previous_end = 0
    waiting_for_content = False
    introduced = False
    for clause, start in clauses:
        gap = text[previous_end:start]
        previous_end = start + len(clause)
        new_line = introduced and gap.isspace() and gap.count("\n") == 1
        continuing_colon = waiting_for_content and new_line
        waiting_for_content = False
        inside_document = documentary_sources and start in documentary_sources
        own_speech = not inside_document and (_SELF_RESET.match(clause) or _REPORT_RESET.match(clause)
                                             or _REPORT_SELF_DECLARATION.match(clause))
        if not continuing_colon and (not new_line and any(char in _SENTENCE_ENDS for char in gap) or own_speech):
            speaker = None
            introduced = False
        head = _REPORT_COMPLEMENT.match(clause)
        if not head and (speaker or inside_document):
            head = _REPORT_CONTINUATION.match(clause)
        if head:
            prefix = _REPORT_PREFIX.match(head["actor"]).end()
            actor = _REPORT_SUFFIX.sub("", head["actor"][prefix:]).rstrip()
            tail = clause[head.end():].lstrip()
            inline = not tail or head["colon"] or tail[0] in {*_QUOTES, '"', "'"} or (
                (comparison(tail) or _HARD_SIGNAL.search(tail) or re.search(_REVISION, tail))
                and not tail.startswith(("的", "过的")) and not re.match(_COUNT, tail)
            )
            if inline and actor in _OWN_SPEAKERS:
                speaker = None
                introduced = False
            elif (inline and actor and not continuing_colon
                    and not actor.startswith(("把", "将", "请", "别", "先", "不要", "谁"))):
                speaker = (actor, start + head.start("actor") + prefix)
                introduced = bool(head["colon"])
                if not tail:
                    waiting_for_content = introduced
                    continue
        if speaker:
            speakers[start] = (*speaker, previous_end)
    return speakers


def _report_source_for_span(reports, start, end):
    return next((speaker for first, speaker in reports.items() if first <= start and end <= speaker[2]), None)


def _documentary_clauses(sentence, *, protect_groups=False):
    for clause, position in _parts(sentence, ",，", protect_groups=protect_groups):
        separator = re.search(r"[:：]", clause)
        header = clause[:separator.start()].rstrip() if separator else ""
        if header and documentary_header(header):
            yield header, position
            content = clause[separator.end():].lstrip()
            if content:
                yield content, position + len(clause) - len(content)
        else:
            yield clause, position


def _documentary_complements(text):
    sources, headers = {}, set()
    for sentence, base in _parts(text, _SENTENCE_ENDS, protect_groups=True):
        document = None
        nested_speech = False
        for clause, position in _documentary_clauses(sentence, protect_groups=True):
            start = base + position
            if span := documentary_header(clause):
                first, end = span
                document = clause[first:end], start + first
                headers.add(start)
                nested_speech = False
            elif not document:
                continue
            elif speaker := _REPORT_COMPLEMENT.fullmatch(clause) or _REPORT_CONTINUATION.fullmatch(clause):
                nested_speech = speaker["actor"] not in _OWN_SPEAKERS
            elif adoption := _DOCUMENT_SELF_ADOPTION.match(clause):
                content = clause[adoption.end():].strip()
                direct = comparison(content) in {"<", "<=", ">", ">="} and re.search(_COUNT, content)
                if ((not nested_speech or _REPORT_SELF_CONTRAST.match(clause)) and not _READBACK_ONLY.search(content)
                        and (direct or _DOCUMENT_ADOPTION_REF.fullmatch(content))):
                    document = None
            if document:
                sources[start] = (*document, start + len(clause))
    return sources, headers


def _clock_separators(candidates):
    return {
        item["span"]["start"] + offset
        for item in candidates if item["kind"] == "clock"
        for offset, value in enumerate(item["source"]) if value in ":："
    }


def _labeled_clause(text: str, start: int, clock_separators: set[int]) -> re.Match | None:
    match = _LABELED_CLAUSE.match(text)
    if match and start + match.start("separator") not in clock_separators:
        return match
    return None


def _looks_labeled(label: str) -> bool:
    return bool(re.fullmatch(_LABEL, label)) or not bool(_NON_OPTION_LABEL.search(label))


def _unquote(fragment: str) -> str:
    return fragment.strip(" \t\r：:《》«»「」『』【】（）()“”‘’\"'")


def _left_option(fragment: str) -> str:
    # Decisions often start with several stacked conversational cues.
    left = _unquote(fragment)
    while match := _CHOICE_START.match(left):
        left = left[match.end():]
    return _unquote(left)


def _plausible_choice(left: str, right: str, sentence: str) -> bool:
    if not all(0 < len(option) <= 100 for option in (left, right)) or left == right:
        return False
    if re.match(r"^(?:不知道|不确定|因此|因为|由于|不能|不太|没想好|不是|很|挺|比较)", right):
        return False
    if re.search(_HEDGE, left) and not re.search(_OPTION_ACTION, left):
        return False
    return bool(
        re.search(_OPTION_HINT, sentence)
        or re.fullmatch(_LABEL, left)
        or re.fullmatch(_LABEL, right)
        or (re.search(_OPTION_ACTION, left) and re.search(_OPTION_ACTION, right))
    )


_DECLARED_PAIR = re.compile(
    r"(?:我想|我)?在[「『“]?(?P<first>[^，,:：、和与]{1,100}?)[」』”]?(?:和|与)"
    r"[「『“]?(?P<second>[^，,:：、和与]{1,100}?)[」』”]?之间选(?:一个)?$"
)


def _explicit_choice_pair(sentence):
    match = _DECLARED_PAIR.fullmatch(sentence)
    if match:
        names = tuple(_unquote(value) for value in match.groups())
        if all(re.fullmatch(r"[\w· -]{1,48}", name) for name in names) and names[0] != names[1]:
            return names
    return ()


def _options(sentences: list[tuple[str, int]], focus: str, clock_separators: set[int]) -> list[str]:
    options = []
    for sentence, start in sentences:
        options.extend(_explicit_choice_pair(sentence))
        labeled = _labeled_clause(sentence, start, clock_separators)
        if labeled and _looks_labeled(labeled["label"]) and not scope_reference(labeled["label"]) and (
            re.fullmatch(_LABEL, labeled["label"])
            or re.search(f"{_MOVE}|{_ONSITE}|{_COST}|{_INCOME}|{_HOUR}", sentence[labeled.end():])
        ):
            options.append(labeled["label"])
        if re.search(r"不是.{0,45}而是|并非.{0,45}而是", sentence):
            continue
        compare_marker = re.search(r"比较|权衡|二选一", sentence)
        pair = re.split(r"还是|或者|或是|\s+vs\.?\s+|[,，]\s*要不", sentence, maxsplit=1, flags=re.IGNORECASE)
        if len(pair) == 1 and compare_marker:
            pair = re.split(r"和|与", sentence[compare_marker.end():], maxsplit=1)
        if len(pair) == 2 and _clauses(pair[0]) and _clauses(pair[1]):
            left = _left_option(_clauses(pair[0])[-1])
            right = _unquote(_clauses(pair[1])[0])
            right = re.sub(r"(?:哪个(?:更|比较)?(?:好|合适|划算)|哪一个(?:更好|合适))$", "", right).strip()
            if _plausible_choice(left, right, sentence):
                options.extend((left, right))
        if focus == "options" or re.search(r"(?:备选|可选|我的选项)(?:有|是)\s*[:：]?", sentence):
            listed = re.sub(r"^(?:备选|可选|我的选项)(?:有|是)\s*[:：]?\s*", "", sentence)
            if re.search(r"[、/]|\s+或\s+|\s+和\s+", listed):
                entries = [_left_option(part) for part in re.split(r"[、/]|\s+或\s+|\s+和\s+", listed)]
                options.extend(part for part in entries if 0 < len(part) <= 100)
    declarations = [
        marker["label"] for sentence, _ in sentences for clause in _clauses(sentence)
        if (marker := _OPTION_DECLARATION.match(clause))
    ]
    if len(set(declarations)) >= 2:
        options.extend(declarations)
    return list(dict.fromkeys(options))[:16]


def _domain(text: str) -> str:
    counts = {
        domain: len(re.findall(pattern, text, flags=re.IGNORECASE))
        for domain, pattern in _DOMAIN_CUES.items()
    }
    primary = [domain for domain in counts if domain in _SPECIFIC_DOMAINS and counts[domain]]
    candidates = primary or [domain for domain in counts if counts[domain]]
    return max(candidates, key=counts.__getitem__) if candidates else "general"


_GENERIC_OPTION_ALIASES = ("教程", "课程", "夜课", "培训", "岗位", "公司", "房源", "公寓", "方案", "项目")


def _option_aliases(options: Iterable[str]) -> dict[str, str]:
    labels = set(options)
    by_alias = {}
    for option in labels:
        core = re.sub(r"^(?:留在|继续|转去|搬去|去|选|读|接受|换到|报名|参加)", "", option)
        candidates = {option, core}
        if match := re.fullmatch(rf"(?:{_LABEL_ROLE})\s*(?P<tag>{_ASCII_LABEL}|{_HAN_LABEL})", core):
            candidates.add(match["tag"])
        for suffix in _GENERIC_OPTION_ALIASES:
            if core.endswith(suffix):
                candidates.add(suffix)
        for alias in candidates:
            if alias:
                by_alias.setdefault(alias, set()).add(option)
    aliases = {alias: next(iter(matches)) for alias, matches in by_alias.items() if len(matches) == 1}
    aliases.update((label, label) for label in labels)
    return aliases


def _specific_option_aliases(options: Iterable[str]) -> dict[str, str]:
    labels = set(options)
    return {alias: label for alias, label in _option_aliases(labels).items()
            if alias in labels or alias not in _GENERIC_OPTION_ALIASES}


def _subject(clause: str, aliases: dict[str, str], start: int, clock_separators: set[int]) -> tuple[str, str]:
    content = re.sub(_CONDITION_PREFIX, "", clause, count=1).lstrip()
    labeled = _labeled_clause(content, start + len(clause) - len(content), clock_separators)
    clause = content
    if labeled and _looks_labeled(labeled["label"]) and not scope_reference(labeled["label"]):
        name = labeled["label"]
        return aliases.get(name, name), clause[labeled.end():]
    for name in sorted(aliases, key=lambda item: (-len(item), item)):
        if clause.startswith(name) and len(clause) > len(name):
            if re.fullmatch(_ASCII_LABEL, name) and re.match(r"[A-Za-z0-9]", clause[len(name):]):
                continue
            return aliases[name], clause[len(name):].lstrip()
    match = re.match(rf"(?P<label>{_LABEL})(?=\s*(?:的)?(?:{_ONSITE}|{_MOVE}|{_COST}|{_INCOME}|"
                     rf"{_WEEK}|{_HOUR}|{_CNY_PERIOD}|{PARKING}|{NIGHT}|当前实际排班|实际排班|"
                     rf"不|没|无|是|需要|要求|只|必须|可能|得|要|需))", clause)
    return (aliases.get(match["label"], match["label"]), clause[match.end():].lstrip()) if match else ("", clause)


def _claim(kind: str, field: str, subject: str, value: str, unit: str, source: str,
           operator=None) -> dict[str, str]:
    item = {"kind": kind, "field": field, "subject": subject, "value": value, "unit": unit, "source": source}
    if operator is not None:
        item["operator"] = operator
    return item


def _qualify(clause: str, base_kind: str, context: str, strict: bool = False) -> str:
    if context:
        return context
    if re.search(_HEDGE, clause):
        return "estimate"
    return "strict_constraint" if strict and base_kind == "constraint" else base_kind


def _historical(clause: str) -> bool:
    for match in re.finditer(_PREVIOUS, clause):
        if match[0] not in {"之前", "以前"} or not re.search(rf"(?:{_DATE})\s*$", clause[:match.start()]):
            return True
    return False


_HOUR_WINDOW = re.compile(rf"(?P<count>{_COUNT})\s*(?:个\s*)?(?P<cycle>周|星期|礼拜|天|月|年)"
                          r"(?P<end>\s*(?:之内|以内|内))?")
_CALENDAR_WEEK = re.compile(r"(?:本|这|上|下)(?:个)?\s*(?:自然)?\s*(?:周|星期|礼拜)")
_NON_RECURRING_WEEK = re.compile(r"(?:接下来|未来|连续|过去|滚动|任意|第|前|后|最近|近|仅|只|头|末|这|那|就)\s*$")
_REJECTED_HOUR_BOUND = re.compile(r"(?:不行|不合适|不能接受|不可接受)\s*$")
_COMPOUND_HOUR_BOUND = re.compile(r"(?:并且|而且|同时|还)[^，,；;]{0,12}(?:不得|不能|必须|不许|至少|最多)|否则")
_ADJACENT_HOUR_QUALIFIER = re.compile(
    r"^(?:但(?:是)?|不过)?\s*(?:(?:这|该)(?:个|项|条)?(?:限制|要求|上限|下限|说法)?\s*)?"
    r"(?:(?:也|都)?(?:不行|不合适|不能接受|不可接受)$|"
    r"只是(?:一个|个)?(?:示例|例子|假设|建议)|仅供参考|先作为(?:示例|假设)|"
    r"(?:如果|要是)[^，,]+的话$|只(?:在|适用|用于)|仅(?:在|适用|用于)|前提是)"
)


def _weekly_hours_issue(text, following=""):
    duration = re.search(_HOUR, text)
    if not duration:
        return None
    operator = comparison(text)
    if operator and (_REJECTED_HOUR_BOUND.search(text) or _ADJACENT_HOUR_QUALIFIER.match(following)
                     or _COMPOUND_HOUR_BOUND.search(text, duration.end())):
        return "VERIFY_EXPRESSION"
    if _CALENDAR_WEEK.search(text):
        return "VERIFY_PERIOD"
    for scope in _HOUR_WINDOW.finditer(text):
        head = text[:scope.start()]
        if (scope["cycle"] in {"周", "星期", "礼拜"} and _qualified_number(scope["count"]) == "1"
                and not scope["end"]):
            if re.search(r"每\s*$", head) or not operator and not _NON_RECURRING_WEEK.search(head):
                continue
        return "VERIFY_PERIOD"
    return None


def _numeric_claims(
    clause: str, subject: str, source: str, context: str, focus: str, *, hours_issue=None,
) -> list[dict[str, str]]:
    if quantity_scope_issue(clause) or comparison_modality(clause) == "PREFERENCE":
        return []
    equality = EXACT_COMPARATORS.search(clause)
    if (equality and (equality.lastgroup == "inequality" or _HARD_SIGNAL.search(clause))
            or subject and not context and _PHRASE_NEGATED.search(clause)):
        return []

    unit_matches = []
    weekly = re.search(_WEEK, clause)
    conditional_onsite = context == "conditional" and bool(re.search(r"上班|去(?:一|两|\d)天", clause))
    if re.search(_ONSITE, clause) or conditional_onsite:
        if weekly or focus in {"onsite", "onsite_max"}:
            unit_matches.append(("onsite", "onsite_max", "days/week", _DAY, _ONSITE))
    if re.search(_HOUR, clause) and (weekly or focus in {"hours", "hours_max"}):
        unit_matches.append(("hours", "hours_max", "hours/week", _HOUR, _HOUR))
    currency_allowed = not re.search(NON_CNY, clause, flags=re.IGNORECASE) and not re.search(NON_MONTHLY, clause)
    if currency_allowed and re.search(_INCOME, clause) and income_basis(clause) is not None:
        unit_matches.append(("income", "income_min", "yuan/month", r"(?:元|块钱?)?", _INCOME))
    if currency_allowed and re.search(_COST, clause):
        unit = "yuan/month" if re.search(_CNY_PERIOD, clause) else "yuan"
        if unit == "yuan/month" or not re.search(rf"{_WEEK}|每年|每季|按年|[/／]\s*年", clause):
            unit_matches.append(("cost", "cost_max", unit, r"(?:元|块钱?)?", _COST))
    elif currency_allowed and re.match(r"^(?:房源|房子|公寓)", subject) and re.search(_CNY_PERIOD, clause):
        unit_matches.append(("cost", "cost_max", "yuan/month", r"(?:元|块钱?)", _CNY_PERIOD))
    elif currency_allowed and subject and re.fullmatch(rf"(?:只)?(?:要|收)\s*{_COUNT}\s*(?:元|块钱?)", clause):
        unit_matches.append(("cost", "cost_max", "yuan", r"(?:元|块钱?)", ""))

    if context == "revision" and not unit_matches and focus in _UNITS and currency_allowed:
        base = _BOUNDED_BASE.get(focus, focus)
        suffix = {"onsite": _DAY, "hours": _HOUR}.get(base, r"(?:元|块钱?)?")
        unit_matches.append((base, focus, _UNITS[focus], suffix, ""))

    result = []
    for base, hard, unit, suffix, metric in unit_matches:
        if base == "hours" and hours_issue:
            continue
        segment = clause
        marker = list(re.finditer(_REVISION, clause))
        if marker:
            segment = clause[marker[-1].end():]
        if base in {"cost", "income"} and not marker:
            metric_start = re.search(metric, segment)
            if metric_start:
                head = segment[:metric_start.start()]
                # An amount before the metric is acceptable if directly tied to a currency.
                if not re.search(rf"{_COUNT}\s*(?:元|块钱?|人民币)\s*(?:的)?\s*$", head):
                    segment = segment[metric_start.end():]
        matches = list(re.finditer(rf"(?P<count>{_COUNT})\s*(?:{suffix})", segment))
        if len(matches) != 1:
            continue
        [amount] = matches
        if base in {"income", "cost"}:
            trailing = segment[amount.end():].lstrip(" \t\u3000")
            trailing_unit = _COMPOSED_UNIT.match(trailing)
            if (trailing_unit and trailing_unit.lastgroup != "currency"
                    or not trailing_unit and not re.search(CNY, amount[0], re.IGNORECASE)
                    and re.search(CNY, trailing, re.IGNORECASE)):
                continue
        value = _qualified_number(amount["count"])
        if value is None:
            continue
        if base == "onsite" and Decimal(value) > 7:
            continue
        operator = comparison(re.sub(_CORRECTION, "", clause, count=1) if context == "previous" else clause)
        if operator == "UNKNOWN":
            continue
        strict = operator in {"<", ">"}
        if operator:
            hard = _BOUND_DIRECTION[base][int(operator.startswith("<"))]
        if context == "revision" and not operator and _BOUNDED_BASE.get(focus) == base:
            hard = focus
        budget = base == "cost" and bool(re.search(r"预算", clause))
        if budget and operator is None and _PHRASE_NEGATED.search(clause):
            continue
        condition_limit = conditional_onsite and bool(re.search(r"只(?:需要|需|要|用)", clause))
        revision_limit = context == "revision" and focus == hard and focus not in _MEASUREMENT_FIELDS
        known_limit = bool(operator or budget or condition_limit or revision_limit)
        field = hard if known_limit and not subject else base
        if field == hard and base == "cost" and unit != "yuan":
            continue
        if known_limit and subject:
            # The observed cap on a particular option is not a point measurement.
            if context != "conditional":
                kind = "estimate"
            else:
                kind = context
        else:
            kind = _qualify(clause, "constraint" if field == hard else "measurement", context, strict)
            if not context and re.search(r"承诺|据说|据称|转述|预计|打算|声称", clause):
                kind = "estimate"
        if base in {"income", "cost"} and not (
            re.search(_MONEY_MARK, clause, flags=re.IGNORECASE) or metric or focus in _UNITS
        ):
            continue
        if field == base and not subject and focus != base:
            continue
        # A bare revision must retain the old strictness check at confirmation.
        typed = (operator or bound_operator(field, kind, clause)) if field == hard else None
        if context == "revision" and operator is None:
            typed = None
        result.append(_claim(kind, field, subject if field == base else "", value, unit, source, typed))
    return result


def _move_claim(
    clause: str, subject: str, source: str, context: str,
) -> dict[str, str] | None:
    if _NO_HARD_MOVE.search(clause) or re.search(_MOVING_OBJECT, clause):
        return None
    if not subject and (reluctant := _RELUCTANT_MOVE.search(clause)):
        return _claim(context or "preference", "preference", "", reluctant[0], "", source)
    match = (_MOVE_REQUIRED if subject else _MOVE_ALLOWED).search(clause)
    if not match:
        return None
    flag = match["flag"]
    negative = flag.startswith(("不", "没", "无", "免"))
    if not subject and flag in {"可以考虑", "愿意"}:
        return _claim(context or "preference", "preference", "", match[0], "", source)
    kind = "estimate" if re.search(_HEDGE, clause) else _qualify(
        clause, "measurement" if subject else "constraint", context,
    )
    return _claim(
        kind,
        "move_required" if subject else "move_allowed",
        subject,
        "no" if negative else "yes",
        "",
        source,
    )


def _narrative(clause: str, source: str, context: str, subject: str) -> list[dict[str, str]]:
    result = []
    for field, pattern in (("goal", _GOAL), ("preference", _PREF)):
        if match := pattern.search(clause):
            value = match["value"].strip()
            if field == "preference" and match[0].startswith(("不喜欢", "不想", "我不喜欢", "我不想")):
                value = match[0].strip()
            if not (field == "preference" and re.match(r"(?:权重|百分之)", value)):
                result.append(_claim(context or field, field, subject, value, "", source))
    if match := _OPEN_DEADLINE.search(clause):
        result.append(_claim(context or "deadline", "deadline", subject, "无固定期限", "", source))
    elif re.search(_DEADLINE_CONTEXT, clause) and (match := _DEADLINE.search(clause)):
        strict_date = re.search(r"最晚|必须|要求|截止|到期|要在", clause)
        hoped_for = re.search(r"希望|想要|最好|理想(?:是|为)|争取", clause)
        if strict_date or (match["edge"] and not hoped_for):
            result.append(_claim(_qualify(clause, "deadline", context), "deadline", subject, match[0].strip(), "", source))
    return result


def _focus_answer(source: str, focus: str, subject: str, *, compose=False) -> dict[str, str] | None:
    if len(source) > 160 or _NO_ASSERTION.fullmatch(source):
        return None
    clause = source.strip("。！？!?；; \t\n")
    if focus in _BOOLEAN_FIELDS:
        good, bad = ("可以|能|接受|同意|行|可|能搬|可以搬", "不能|不可以|不行|不接受|不搬|无法|不行的")
        if focus == "move_required":
            good, bad = ("是|需要|必须|要|要搬|需要搬|必须搬", "不用|不需要|无需|不必|否|不需要搬|不用搬")
        if re.fullmatch(good, clause):
            value = "yes"
        elif re.fullmatch(bad, clause):
            value = "no"
        else:
            return None
        return _claim("constraint" if focus == "move_allowed" else "measurement", focus, subject, value, "", source)
    if focus in _UNITS:
        if compose and focus.startswith("hours") and _weekly_hours_issue(clause):
            return None
        suffix = r"(?:元|块钱?|人民币)?(?:[/／]\s*月)?"
        if focus.startswith("onsite"):
            suffix = rf"(?:{_DAY})?(?:\s*[/／]\s*周)?"
        if focus.startswith("hours"):
            suffix = rf"(?:{_HOUR})?(?:\s*[/／]\s*周)?"
        cue = rf"(?:{COMPARATORS.pattern}|底线)"
        match = re.fullmatch(
            rf"(?:{_WEEK})?\s*(?:{cue}\s*)?[¥￥]?(?P<count>{_COUNT})\s*{suffix}\s*(?P<hedge>左右|上下)?",
            clause,
        )
        if not match or quantity_scope_issue(clause, one_time=focus.startswith("cost")):
            return None
        if (value := _qualified_number(match["count"])) is None:
            return None
        if focus.startswith("onsite") and Decimal(value) > 7:
            return None
        operator = comparison(clause)
        if operator and not match["hedge"] and (operator == "UNKNOWN" or (
            focus in NUMERIC_BOUND_FIELDS and not bound_operator(focus, "constraint", clause, operator)
        )):
            return None
        kind = "measurement" if focus in _MEASUREMENT_FIELDS else "constraint"
        if operator and kind == "measurement" or match["hedge"]:
            kind = "estimate"
        elif operator in {"<", ">"}:
            kind = "strict_constraint"
        unit = "yuan/month" if _UNITS[focus] == "yuan" and re.search(r"[/／]\s*月", clause) else _UNITS[focus]
        typed = (operator or bound_operator(focus, kind, clause)) if focus in NUMERIC_BOUND_FIELDS and kind != "estimate" else None
        return _claim(kind, focus, subject, value, unit, source, typed)
    if focus == "deadline" and (re.fullmatch(_DEADLINE, clause) or _OPEN_DEADLINE.fullmatch(clause)):
        return _claim("deadline", "deadline", "", clause, "", source)
    if focus in {"goal", "preference"} and not re.search(rf"{_HEDGE}|如果|除非|权重|概率", clause):
        return _claim(focus, focus, "", clause, "", source)
    return None


def _conditional_start(clauses: list[str]) -> int:
    for index, clause in enumerate(clauses):
        if re.search(_CONDITION, clause):
            return index
    for index, clause in enumerate(clauses):
        if re.search(rf"(?:就|才)(?:可以|能|愿意)(?:考虑)?\s*(?:{_MOVE})", clause):
            for preceding in range(index, max(index - 2, -1), -1):
                if re.search(rf"{_WEEK}|{_ONSITE}", clauses[preceding]):
                    return preceding
    return len(clauses)


_JOINT_PAIR = rf"(?:(?:{RENT})\s*(?:和|与|及|加(?:上)?|[+＋、])\s*(?:{PARKING})|(?:{PARKING})\s*(?:和|与|及|加(?:上)?|[+＋、])\s*(?:{RENT}))"
_NIGHT_POLICY = re.compile(
    rf"(?:我(?:目前|绝对)?|本人)?(?:不能|不得|不接受|不允许|拒绝|接受不了|不能接受)(?:上|排|任何)?(?:{NIGHT})"
    rf"|(?:我的)?(?:{NIGHT})(?:零容忍|必须为零|(?:一个|一次|一晚)都不能(?:上|有|接受)?)"
    rf"|(?:我)?(?:{NIGHT})(?:一个|一次|一晚)都(?:不接受|不能接受|不能上|不行|不可以)"
    rf"|(?:我|本人)?(?:只考虑|只接受)(?:没有|不含|无)(?:{NIGHT})(?:的)?(?:岗位|工作|安排)"
)
_NIGHT_ACTUAL = re.compile(
    rf"(?:已经核对的|已核对的|核对过的|当前|目前|本期|现行)?实际(?:排班|班表)(?:显示|里|中|表明|[:：])?"
    rf"(?:(?P<no>无|没有|不含|未安排|没有安排)|(?P<yes>有|包含|安排了?))(?:任何|了)?(?:{NIGHT})"
)
_SIMPLE_RELOCATION_EXCEPTION = re.compile(
    rf"(?:如果|只要|若)?\s*(?:我\s*)?(?:{_WEEK})\s*(?:{_ONSITE})?\s*(?:{_UPPER})\s*{_COUNT}\s*"
    rf"(?:{_DAY})(?:\s*(?:{_ONSITE}))?\s*[,，]?\s*(?:我\s*)?(?:那么|则|就)\s*(?:可以|能)\s*(?:{_MOVE})"
)
_HARD_SIGNAL = re.compile(rf"上限|下限|底线|不可以|不能|不得|务必|严禁|必须|零容忍|一律不要|不接受|硬约束|{ABSOLUTE_NEGATION}|只(?:考虑|接受)")
_BOUND_SIGNAL = re.compile(rf"(?:{_UPPER}|{_LOWER}|{_UPPER_STRICT}|{_LOWER_STRICT})")
_OPTION_REFERENCE = re.compile(
    r"这(?:个|项|份|家)(?:方案|岗位|公司|项目|选项)?|那(?:个|项|份|家)|另外(?:的|一个)?|另一个|"
    r"后者|前者|它|(?=其(?:的|每|不|预算|月薪|工时|到岗))其|第[一二三四五六七八九0-9](?:个|项|份)|其他方案|别的岗位"
)
_PHRASE_NEGATED = re.compile(r"不是(?:说)?|并非|不一定|未必|没说|从没说|从未说")
_NEGATION_SIGNAL = re.compile(r"未|没|无|不能|不得|不可以|不允许|不接受|拒绝|不[低小少高大多]于|不超过")
_RETRACTION = re.compile(
    r"(?:预算|上限|底线|约束|前面说的|之前说的|上一条)(?:.{0,12})(?:撤回|取消|作废|不再适用)"
    r"|(?:撤回|取消|作废)(?:.{0,12})(?:预算|上限|底线|约束|前面说的|之前说的|上一条)"
)
_MISSING_EVIDENCE = re.compile(
    r"还没(?:问|定|拿到|查|核实|决定|选定)|还没(?:有)?资料|没有资料|还没有(?:书面)?(?:报价|回复)|"
    r"还未(?:知|问|定|核对|决定|确认|核实)|尚未(?:知|定|核对|确认|核实)|(?:还|也)?不清楚|不知道|"
    r"未核实|未确认|未知|没谱|没法查|无法查|预测不了|有待核实|得问|要问|待确认|待核实|是真是假"
)
_CONDITIONAL_REFUSAL = re.compile(r"(?:我(?:就|也)?|(?:那|那么|则|就)我?)(?:不(?:去|选|签|做|干|买|租|上|报名|参加|接受|考虑|换)|拒绝)")
_OPTION_EXAMPLE_SUFFIX = re.compile(r'(?:[」』”"]|[,，]\s*这)\s*只是举例$')
_PERSONAL_BUDGET_REQUIREMENT = r"(?:我(?:本人|自己)?|本人)\s*要求\s*"
_BUDGET_PERIOD = r"(?:(?:本|下|每|这)(?:周|月|季度|年)\s*)?"
_BUDGET_CLAUSE_CHAR = r"(?:[^，,。！？!?]|(?<=\d)[,，](?=\d))"
_BUDGET_OR = r"(?:或者|或(?!者|许|然))"
_BUDGET_SCOPE_PREFIX = (
    r"(?:(?P<actor>[\u4e00-\u9fff]{1,8}?)\s*(?:说|称|表示)\s*[:：]?\s*)?"
    rf"(?:(?:但(?:是)?|而|不过)?\s*{_PERSONAL_BUDGET_REQUIREMENT})?"
    rf"(?:(?P<condition>(?:如果|假如|若|要是)[^，,]{{1,32}})[,，]\s*(?:{_PERSONAL_BUDGET_REQUIREMENT})?)?"
)
_BUDGET_ALTERNATIVE = re.compile(
    rf"{_BUDGET_SCOPE_PREFIX}{_BUDGET_PERIOD}预算{_BUDGET_CLAUSE_CHAR}*?(?:以内|以下)\s*"
    rf"(?:[,，]?\s*{_BUDGET_OR}{_BUDGET_CLAUSE_CHAR}+(?:[,，]\s*(?:其他|其它|其余)(?:的)?(?:条件|要求)(?:不变|保留|照旧))?"
    r"|[,，]?\s*或(?:者)?[^。！？!?]+才考虑)"
)
_NUMERIC_BUDGET_HEAD = re.compile(
    rf"{_BUDGET_SCOPE_PREFIX}(?P<paired>要么\s*)?{_BUDGET_PERIOD}(?:总)?预算\s*"
    rf"(?:(?P<bound>{COMPARATORS.pattern})\s*(?:(?:为|是)\s*)?{_COUNT}\s*(?:{CNY})?\s*(?:以内|以下)?"
    rf"|{_COUNT}\s*(?:{CNY})?\s*(?:以内|以下))"
)
_BUDGET_OR_BRANCH = re.compile(rf"{_BUDGET_OR}\s*\S")
_BUDGET_PAIRED_BRANCH = re.compile(r"(?:、\s*)?要么\s*\S")
_INDEPENDENT_BUDGET = re.compile(
    rf"(?:但(?:是)?|而|不过)\s*{_PERSONAL_BUDGET_REQUIREMENT}{_BUDGET_PERIOD}预算\s*"
    rf"(?:{_COUNT}\s*(?:{CNY})\s*(?:以内|以下)|(?P<bound>{COMPARATORS.pattern})\s*{_COUNT}\s*(?:{CNY}))"
)
_BUDGET_LEADING_REPORT = re.compile(
    rf"(?P<actor>[\u4e00-\u9fff]{{1,8}}?)\s*(?:{'|'.join(sorted(REPORTING_CUES))})"
    r"\s*[:：]?\s*(?=如果|假如|若|要是|必须|务必)"
)
_UNSUPPORTED_LOGIC = re.compile(r"或者|要么|二者择一|至少一项|两者之一|但(?:我(?:只|还|又)|是)|除非|否则")
_DURATION_BOUNDARY = re.compile(rf"{_COUNT}\s*(?:天|周|个月|月|小时)\s*内")
_LEXICAL_DATE = re.compile(
    rf"\d{{4}}[-‐‑−]\d{{1,2}}[-‐‑−]\d{{1,2}}(?:前|以后|之后)?|{_DEADLINE.pattern}"
)
_CLOCK = re.compile(
    rf"(?<!{_NUMERAL})(?<!十)(?P<meridiem>凌晨|早上|上午|中午|下午|傍晚|晚上)?"
    rf"(?P<hour>{_NUMERAL}{{1,2}}|[一二]?十[一二三四五六七八九]?)点(?:钟)?"
    rf"(?:(?P<minute>{_COUNT})分(?!钟)|(?P<half>半))?(?P<edge>之前|以前|前|之后|以后|后)?(?!{_NUMERAL})"
)
_COLON_CLOCK = re.compile(
    r"(?<![A-Za-zＡ-Ｚａ-ｚ0-9０-９:：])(?P<hour>[0-9０-９]{1,2})[:：](?P<minute>[0-9０-９]{2})"
    r"(?![A-Za-zＡ-Ｚａ-ｚ0-9０-９:：])(?P<edge>之前|以前|前|之后|以后|后)?"
)
_CLOCK_ACTION = re.compile(r"\s*(?:开始|签到|开会|发车)")
_CLOCK_NON_TIME_PREFIX = re.compile(r"(?:配比|比例|版本|编号|按|题目中的)\s*$")
_CLOCK_WINDOW = re.compile(r"维护窗口\s*(?:从)?\s*$")
_CLOCK_WINDOW_END = re.compile(r"\s*(?:之间)?\s*(?:[，,。！？!?；;]|$)")
_AM = {"凌晨", "早上", "上午"}
_PM = {"下午", "傍晚", "晚上"}
_LEXICAL_NUMERAL = re.compile(rf"(?P<percent>百分之)?(?P<count>{_COUNT})\s*(?P<suffix>[%％]|成)?")
_LEXICAL_UNIT = re.compile(
    rf"(?P<currency>{NON_CNY}|{CNY})|(?P<hour>(?:个\s*)?(?:小时|钟头))|"
    r"(?P<minute>分钟)|(?P<second>秒)|(?P<workday>工作日)|(?P<day>天|日)|(?P<week>周)|(?P<month>个月|月)|"
    r"(?P<count>次|个|人|套)|(?P<distance>公里|千米|米)",
    re.IGNORECASE,
)
_COMPOSED_NUMERAL = re.compile(_LEXICAL_NUMERAL.pattern.replace(_COUNT, _COMPOSED_COUNT) + rf"(?P<tenth_tail>(?<=成){_NUMERAL})?")
_COMPOSED_UNIT = re.compile(
    rf"(?P<quarter_hour>刻钟)|(?P<workday>(?:个\s*)?(?:实际\s*)?工作日)|"
    rf"(?P<minute_short>分(?=\s*{_COMPOSED_COUNT}\s*秒))|"
    r"(?P<kilometer>公里|千米)|(?P<meter>米)|(?P<kilogram>千克|公斤)|(?P<gram>克)|"
    + _LEXICAL_UNIT.pattern.replace("|(?P<workday>工作日)", "").removesuffix("|(?P<distance>公里|千米|米)"),
    re.IGNORECASE,
)
_UNIT_WITH_SUBUNITS = re.compile(
    r"(?P<decimeter>分米)|(?P<centimeter>厘米)|(?P<millimeter>毫米)|" + _COMPOSED_UNIT.pattern, re.IGNORECASE,
)
_EXTENDED_UNITS = re.compile(r"(?P<milliliter>毫升)|(?P<liter>升)|" + _UNIT_WITH_SUBUNITS.pattern, re.IGNORECASE)
_VOLUME_MEASURE = re.compile(r"容量|容积|体积|[水油液]量")
_UNIT_TAIL = re.compile(_COUNT)
_UNIT_TAIL_DIGITS = re.compile(rf"{_NUMERAL}{{1,3}}")
_UNIT_TAIL_BOUNDARY = re.compile(r"\s*(?:$|[。！？!?，,；;：:.“”‘’「」『』\"'\n～~－—-]|到|至|才|以内|以下|以上|为准)")
_DECIMAL_TAIL_UNITS = {"meter", "centimeter", "kilogram"}
_HALF_TAIL_UNITS = {"kilometer", "meter", "decimeter", "centimeter", "millimeter", "kilogram", "gram",
                    "liter", "milliliter"}
_CURRENCY_PREFIX = re.compile(rf"(?:{NON_CNY}|人民币|(?<![A-Za-z])(?:CNY|RMB)|[¥￥])\s*$", re.IGNORECASE)
_PERIODS = re.compile(
    rf"(?P<month>{MONTH}|月薪)|(?P<week>{_WEEK})|(?P<year>每年|按年|[/／]\s*年|年薪)"
    r"|(?P<day>每天|每日|按日|[/／]\s*[天日])"
    r"|(?P<event>每次|单次|按次|[/／]\s*次)",
)
_CYCLE_UNITS = {
    "天": "day", "日": "day", "周": "week", "星期": "week", "礼拜": "week",
    "月": "month", "季": "quarter", "季度": "quarter", "年": "year",
}
_CYCLE = r"星期|礼拜|季度|天|日|周|月|季|年"
_COUNTED_PERIOD = re.compile(
    rf"(?P<prefix>任意(?:连续)?|任何(?:连续)?|滚动|连续|接下来|未来|往后|过去|每)\s*"
    rf"(?P<count>{_COUNT})\s*(?:个\s*)?(?P<cycle>{_CYCLE})"
)
_CALENDAR_PERIOD = re.compile(rf"(?P<prefix>本|这个|这|下个|下|上个|上)\s*(?P<cycle>{_CYCLE})")
_COUNT_PER_CYCLE = re.compile(
    rf"^(?P<count>{_COUNT})\s*(?:个\s*)?(?P<cycle>{_CYCLE})"
    r"(?!\s*(?:[前后内]|以[前后来]|之[前后内]))"
    rf"(?=[^，,。；;]{{0,24}}(?:{_UPPER}|{_LOWER}|允许|仅|只|限)[^，,。；;]{{0,16}}{_COUNT}\s*(?:次|回))"
)
_GUARD_OPENERS = re.compile(rf"前提是|如果说|如果|假如|假设|除非|若是|只要|一旦|万一|要是|只有|若|{_SHORT_GUARD}")
_NESTED_GUARD = re.compile(r"(?:如果|若)(?!.*(?:或|只是|假设|说|否则))[^，,：:？！!?]+")
_SAMPLE_SUFFIX = re.compile(r"(?:只是|仅是|仅为)(?:样稿|示例|草稿)$")
_GUARD_CONTINUATIONS = ("并且", "而且", "同时", "或者", "且", "或", "并")
_BRANCH_MARKER = re.compile(r"(?<![本刚曾已现早也])(?:那么|我(?:就|才|则)|就(?=不|只|得|可|必|要|能|取消)|则|才(?=会|能|可|肯))")
_SCOPE_ONLY = re.compile(r"仅(?:适用|用于)(?:于)?(?P<scope>.+)$")
_SUFFIX_GUARD = re.compile(r"(?:前提是.+|(?:仅|只)在.+(?:时|情况下)(?:才|有效|适用|生效)*|以.+为前提|仅(?:适用|用于).+)$")
_EDIT_MARKER = re.compile(
    rf"(?P<replace>{_REVISION}|更正|修正|刚核实|实际是)|"
    r"(?P<retract>撤回|撤掉|取消|作废|不再适用|不作为强制条件)"
)


def _condition_link(guard, target, polarity="when_true"):
    return {"kind": "condition", "guard": guard, "target": target, "polarity": polarity, "authority": "NONE"}


def _unquoted_boundaries(text):
    """Hide quoted predicates while retaining the original character offsets."""
    result = list(text)
    closing = []
    for offset, character in enumerate(text):
        apostrophe = (character == "'" and 0 < offset < len(text) - 1
                      and text[offset - 1:offset + 2].isascii()
                      and text[offset - 1].isalnum() and text[offset + 1].isalnum())
        if closing and character == closing[-1] and not apostrophe:
            closing.pop()
            result[offset] = " "
        elif character in _QUOTES or character == '"' or character == "'" and not apostrophe:
            closing.append(_QUOTES.get(character, character))
            result[offset] = " "
        elif closing:
            result[offset] = " "
    return "".join(result)


def _condition_relations(sentence, start, clauses, raw_sha256):
    """Attach guard and branch anchors without assuming either branch is true."""
    relations = []
    guard = None
    polarity = "when_true"
    primary_polarity = polarity
    branch_seen = False
    quoted_guard = False
    for index, (clause, pos) in enumerate(clauses):
        target = clause
        target_pos = pos
        prefix_length = next((i for i, char in enumerate(clause) if char.isalnum()), len(clause))
        search = clause[prefix_length:]
        opening = _GUARD_OPENERS.match(search)
        if not opening:
            prefix = re.match(r"^(?:但(?:是)?|可(?:是)?|不过|而)\s*", search)
            if prefix:
                search = search[prefix.end():]
                opening = _GUARD_OPENERS.match(search)
        if not guard and (suffix := _SUFFIX_GUARD.search(clause.rstrip("）)"))):
            prior_clause, prior_pos = clauses[index - 1] if index else ("", pos)
            if suffix.start():
                prior_clause, prior_pos = clause[:suffix.start()].rstrip(" （("), pos
            if prior_clause and (comparison(prior_clause) or _HARD_SIGNAL.search(prior_clause)):
                link = _condition_link(source_anchor(suffix[0], start + pos + suffix.start(), raw_sha256),
                                       source_anchor(prior_clause, start + prior_pos, raw_sha256))
                relations.append((index if suffix.start() else index - 1, link))
                continue
        if opening:
            guard_start = pos + len(clause) - len(search)
            quoted_guard = any(char in _QUOTES or char in "\"'" for char in clause[:prefix_length])
            unquoted = _unquoted_boundaries(clause)[guard_start - pos:]
            boundary = _BRANCH_MARKER.search(unquoted, opening.end())
            primary_polarity = "when_false" if opening[0] == "除非" else "when_true"
            polarity = primary_polarity
            branch_seen = False
            if boundary:
                target_pos = guard_start + boundary.start()
                target = search[boundary.start():]
                guard_end = target_pos
            else:
                guard_end = pos + len(clause)
                target = ""
            source = sentence[guard_start:guard_end].rstrip()
            guard = source_anchor(source, start + guard_start, raw_sha256)
        elif guard and not branch_seen and clause.startswith(_GUARD_CONTINUATIONS):
            guard_start = guard["span"]["start"] - start
            source = sentence[guard_start:pos + len(clause)]
            guard = source_anchor(source, start + guard_start, raw_sha256)
            continue
        elif guard and clause.startswith(ELSE_MARKERS):
            polarity = "when_false" if primary_polarity == "when_true" or not branch_seen else "when_true"
        elif scoped := _SCOPE_ONLY.search(clause):
            guard = source_anchor(scoped["scope"], start + pos + scoped.start("scope"), raw_sha256)
            primary_polarity = polarity = "when_true"
            quoted_guard = False
        if guard and target:
            link = _condition_link(guard, source_anchor(target, start + target_pos, raw_sha256), polarity)
            if quoted_guard:
                link["quoted_guard"] = True
            relations.append((index, link))
            branch_seen = True
    return relations


def _personal_choice_scope(sentence, start, clock_separators):
    label = _labeled_clause(sentence, start, clock_separators)
    if label and re.fullmatch(_LABEL, label["label"]):
        return True
    attribution = external_attribution(sentence)
    if not attribution:
        return True
    choice_cue = re.search(_OPTION_HINT, sentence)
    return bool(choice_cue and choice_cue.start() < attribution.start())


def _personal_choice_segments(sentence, start, clock_separators, reports):
    clauses = list(_documentary_clauses(sentence)) if reports else []
    report_positions = {pos for clause, pos in clauses
                        if _report_source_for_span(reports, start + pos, start + pos + len(clause))}
    if not report_positions:
        if _personal_choice_scope(sentence, start, clock_separators):
            yield sentence, start
        return
    first = end = None
    for clause, pos in (*clauses, ("", len(sentence))):
        if clause and pos not in report_positions:
            first = pos if first is None else first
            end = pos + len(clause)
            continue
        if first is not None:
            if contrast := _REPORT_SELF_CONTRAST.match(sentence, first):
                first = contrast.end()
            part = sentence[first:end]
            if _personal_choice_scope(part, start + first, clock_separators):
                yield part, start + first
        first = None


def _verified_amount(clause):
    """Return a lexical amount only when the clause has a single explicit CNY amount."""
    matches = list(re.finditer(_COUNT, clause))
    if len(matches) != 1 or not re.search(
        rf"(?:{CNY})\s*{_COUNT}|{_COUNT}\s*(?:{CNY})", clause, re.IGNORECASE
    ):
        return None
    return _qualified_number(matches[0][0])


def _joint_claim(clause, subject, source, context):
    if subject or monetary_scope(clause, monthly=True) or not re.search(_JOINT_PAIR, clause):
        return None
    match = re.fullmatch(
        rf"(?:(?:{_REVISION})\s*)?(?:我(?:的|想要)?)?\s*(?:{MONTH}\s*)?{_JOINT_PAIR}\s*"
        rf"(?:都|这两项|两项)?\s*(?:(?:合计|共计|总共|一共|一起|合并|相加|共享|共用|联合|共同)\s*)?"
        rf"(?:(?:{MONTH}|总预算|预算|总额|的|是|为|只能是|{_UPPER}|{_UPPER_STRICT})\s*)*"
        rf"(?:{CNY}\s*)?{_COUNT}\s*(?:{CNY})?\s*(?:{MONTH})?\s*(?:的?预算)?",
        clause,
        re.IGNORECASE,
    )
    operator = comparison(clause)
    if match and (operator in {"<=", "<"} or operator is None and "预算" in clause):
        if (value := _verified_amount(clause)) is not None:
            return _claim(_qualify(clause, "constraint", context, operator == "<"),
                          "rent_parking_max", "", value, "yuan/month", source, operator or "<=")
    return None


def _components(clause, subject, source, context):
    if not subject or monetary_scope(clause, monthly=True) or re.search(REPORTED, clause):
        return []
    for field, metric in (("parking_monthly", PARKING), ("rent_monthly", RENT)):
        if re.fullmatch(
            rf"的?\s*(?:{MONTH}\s*)?(?:{metric})\s*(?:(?:{MONTH}|{_REVISION}|为|是|实际|：|:)\s*)*"
            rf"(?:{CNY}\s*)?{_COUNT}\s*(?:{CNY})?\s*(?:{MONTH})?",
            clause, re.IGNORECASE,
        ):
            if (value := _verified_amount(clause)) is not None:
                return [_claim(_qualify(clause, "measurement", context), field, subject,
                               value, "yuan/month", source)]
    return []


def _night_claim(clause, subject, source, context):
    if not subject and _NIGHT_POLICY.fullmatch(clause):
        return _claim(_qualify(clause, "constraint", context), "night_shift_max", "",
                      "0", "presence", source)
    if subject and not context and (match := _NIGHT_ACTUAL.fullmatch(clause.lstrip("的"))):
        return _claim("measurement", "night_shift_required", subject,
                      "no" if match["no"] else "yes", "presence", source)
    return None


def _span(source, start):
    return {"start": start, "end": start + len(source)}


def _claim_candidate(item, start, guard=None, expression=None):
    source = item["source"]
    expression = source if expression is None else expression
    predicate = COMPARATORS.search(expression)
    return {**item, "kind": "claim", "span": _span(source, start), "role": item["kind"],
            "condition": guard if item["kind"] == "conditional" else None,
            "operator": item.get("operator") or comparison(expression),
            "negation": bool(predicate and predicate["negative"] or _NEGATION_SIGNAL.search(expression)),
            "revision": "replace" if item["kind"] == "revision" else None,
            "source_identity": "current_user", "authority": "NONE", "status": "PROVISIONAL"}


def _period_context(clause, offset, digest, *, compose):
    scopes = []

    def add(match, period, kind, *, cycle, count=1, direction=None):
        if any(match.start() < end and match.end() > start for start, end, _, _ in scopes):
            return
        anchor = source_anchor(match[0], offset + match.start(), digest)
        scope = {"kind": kind, "cycle": cycle, "count": count, "direction": direction, "anchor": anchor}
        if count_source := match.groupdict().get("count"):
            scope["count_anchor"] = source_anchor(count_source, offset + match.start("count"), digest)
        scopes.append((match.start(), match.end(), period, scope))

    if compose:
        for pattern in (_COUNTED_PERIOD, _CALENDAR_PERIOD, _COUNT_PER_CYCLE):
            for match in pattern.finditer(clause):
                parts = match.groupdict()
                cycle, prefix = _CYCLE_UNITS[parts["cycle"]], parts.get("prefix", "")
                count = _qualified_number(parts["count"]) if parts.get("count") else "1"
                if count is None or not count.isdecimal() or not 1 <= int(count) <= 1000:
                    continue
                if pattern is _CALENDAR_PERIOD:
                    direction = "next" if prefix.startswith("下") else "previous" if prefix.startswith("上") else "current"
                    kind = "CALENDAR_WINDOW"
                elif pattern is _COUNT_PER_CYCLE or prefix == "每":
                    direction, kind = None, "RECURRENCE"
                elif prefix.startswith(("任", "滚动")):
                    direction, kind = None, "ROLLING_WINDOW"
                else:
                    direction = "past" if prefix == "过去" else None if prefix == "连续" else "future"
                    kind = "RELATIVE_WINDOW"
                period = cycle if count == "1" else f"{count}{cycle}s"
                add(match, period, kind, cycle=cycle, count=int(count), direction=direction)
    for match in _PERIODS.finditer(clause):
        if compose and match.lastgroup == "week" and re.fullmatch(r"一\s*(?:周|星期|礼拜)|周内", match[0]):
            continue
        add(match, match.lastgroup, "RECURRENCE", cycle=match.lastgroup)
    return scopes


def _colon_clock_matches(text):
    for match in _COLON_CLOCK.finditer(text):
        hour, minute = int(match["hour"]), int(match["minute"])
        if hour <= 23 and minute <= 59:
            yield match, f"{hour:02d}:{minute:02d}"


def _colon_clocks(text, spoken):
    candidates = list(_colon_clock_matches(text))
    accepted = set()
    for match, _ in candidates:
        if (_CLOCK_ACTION.match(text, match.end())
                and not _CLOCK_NON_TIME_PREFIX.search(text, 0, match.start())):
            accepted.add(match.start())

    ordered = sorted((*spoken, *candidates), key=lambda item: item[0].start())
    for (first, first_time), (last, last_time) in zip(ordered, ordered[1:]):
        if (not first["edge"] and not last["edge"] and first_time < last_time
                and text[first.end():last.start()] == "到"
                and _CLOCK_WINDOW.search(text, 0, first.start())
                and _CLOCK_WINDOW_END.match(text, last.end())):
            accepted.update((first.start(), last.start()))
    return [item for item in candidates if item[0].start() in accepted]


def _malformed_decimal_spans(text):
    for match in _DECIMAL_CHAIN.finditer(text):
        parts = _DECIMAL_POINT.split(match[0])
        if len(parts) > 2 or not parts[1] and _COMPOSED_UNIT.match(text[match.end():].lstrip(" \t\u3000")):
            yield match


def _resolve_unit_tail(text, candidate, start, digest, *, extended_dimensions=False, complete_quantity_frames=False):
    unit = candidate["unit"]
    unit_anchor = candidate["unit_anchor"]
    if (not unit or candidate["reading"] != "LITERAL" or candidate["period"] or not unit_anchor
            or unit_anchor["span"]["start"] < candidate["span"]["end"]):
        return
    end = unit_anchor["span"]["end"]
    tail = _UNIT_TAIL.match(text, end)
    unit_pattern = _EXTENDED_UNITS if extended_dimensions else _UNIT_WITH_SUBUNITS
    if tail is None or unit_pattern.match(text, tail.end()):
        return
    half = extended_dimensions and tail[0] == "半" and unit in _HALF_TAIL_UNITS
    if not (_UNIT_TAIL_BOUNDARY.match(text, tail.end())
            or complete_quantity_frames and half and POSTFIX_QUANTITY_BOUND.match(text, tail.end())):
        return
    if not half and tail[0] in {"半", "个半", "一个半"}:
        return
    digits = unicodedata.normalize("NFKC", tail[0]).translate(_CHINESE_DIGITS)
    value = Decimal(candidate["value"])
    whole = (re.fullmatch(_HALF_INTEGER, candidate["source"]) and value == value.to_integral_value() and value < 10**12)
    combined = None
    if whole and half:
        combined = value + Decimal("0.5")
    elif (whole and unit in _DECIMAL_TAIL_UNITS and _UNIT_TAIL_DIGITS.fullmatch(tail[0])
          and digits.isascii() and digits.isdigit() and not re.search(r"[两俩]", tail[0])):
        combined = value + Decimal(digits).scaleb(-len(digits))
    raw = text[start:tail.end()]
    candidate.update(source=raw, span=_span(raw, start), tail_anchor=source_anchor(tail[0], end, digest),
                     reading="LITERAL" if combined is not None else "UNQUALIFIED_UNIT_TAIL",
                     value=format(combined.normalize(), "f") if combined is not None else None)


def _literal_liter(text, start, end, segments, *, complete_quantity_frames=False):
    if _UNIT_TAIL_BOUNDARY.match(text, end):
        return True
    tail = _UNIT_TAIL.match(text, end)
    if tail and (_EXTENDED_UNITS.match(text, tail.end()) or tail[0] == "半" and (
        _UNIT_TAIL_BOUNDARY.match(text, tail.end())
        or complete_quantity_frames and POSTFIX_QUANTITY_BOUND.match(text, tail.end())
    )):
        return True
    clause_start = next((left for left, right, _ in segments if left <= start < right), start)
    return bool(_VOLUME_MEASURE.search(text, clause_start, start))


def _lexical_candidates(text, raw_sha256, *, compose=False, qualify_unit_tails=False, extended_dimensions=False,
                        complete_quantity_frames=False, bound_digit_at=None):
    numeral_pattern = _COMPOSED_NUMERAL if compose else _LEXICAL_NUMERAL
    unit_pattern = (_UNIT_WITH_SUBUNITS if qualify_unit_tails else _COMPOSED_UNIT) if compose else _LEXICAL_UNIT
    if compose and extended_dimensions:
        unit_pattern = _EXTENDED_UNITS
    calendars = list(_LEXICAL_DATE.finditer(text))
    durations = [match for match in calendars if _DURATION_BOUNDARY.fullmatch(match[0])]
    dates = [match for match in calendars if match not in durations]
    malformed_decimals = tuple(_malformed_decimal_spans(text)) if compose else ()
    clocks = []
    if compose:
        for match in _CLOCK.finditer(text):
            hour = _number(match["hour"])
            minute_token = match["minute"] or "0"
            if _DECIMAL_POINT.search(minute_token):
                continue
            minute = "30" if match["half"] else _number(minute_token)
            if (hour is not None and minute is not None and int(hour) < 24
                    and Decimal(minute) == int(Decimal(minute)) and 0 <= Decimal(minute) < 60):
                known_hour = int(hour)
                period = match["meridiem"]
                if period in _AM and known_hour == 12:
                    known_hour = 0
                elif period in _PM and 1 <= known_hour < 12:
                    known_hour += 12
                elif period == "中午" and 1 <= known_hour <= 2:
                    known_hour += 12
                clocks.append((match, f"{known_hour:02d}:{int(Decimal(minute)):02d}"))
        clocks.extend(_colon_clocks(text, clocks))
        clocks.sort(key=lambda item: item[0].start())
    segments = []
    for sentence, start in _parts(text, _SENTENCE_ENDS):
        for clause, offset in _parts(sentence, ",，"):
            pos = start + offset
            segments.append((pos, pos + len(clause), _period_context(clause, pos, raw_sha256, compose=compose)))
    candidates = [
        {"kind": "date", "source": match[0], "span": _span(match[0], match.start()),
         "reading": "UNANCHORED_DATE", "value": None, "unit": None,
         "period": None, "authority": "NONE"}
        for match in dates
    ]
    for hit, clock in clocks:
        candidates.append({"kind": "clock", **source_anchor(hit[0], hit.start(), raw_sha256),
                           "reading": "UNANCHORED_CLOCK", "local_time": clock,
                           "edge": hit["edge"], "meridiem": hit.groupdict().get("meridiem"), "authority": "NONE"})
    excluded = dates + [match for match, _ in clocks]
    occupied_end = 0
    for match in numeral_pattern.finditer(text):
        if match.start() < occupied_end:
            continue
        if any(match.start() < date.end() and match.end() > date.start() for date in excluded):
            continue
        source = match[0].rstrip()
        end = match.start() + len(source)
        unit_start = end
        while unit_start < len(text) and text[unit_start] in " \t\u3000":
            unit_start += 1
        unit_match = unit_pattern.match(text, unit_start)
        if (unit_match and unit_match.lastgroup == "liter"
                and not _literal_liter(text, match.start(), unit_match.end(), segments,
                                       complete_quantity_frames=complete_quantity_frames)):
            unit_match = None
        prefix = _CURRENCY_PREFIX.search(text, max(0, match.start() - 16), match.start()) if compose else None
        previous = candidates[-1] if candidates else {}
        attached_half = (compose and not unit_match and match["count"] == "半" and previous.get("unit") == "hour"
                         and previous["unit_anchor"]["span"]["end"] == match.start())
        if (compose and extended_dimensions and match["count"] == "半" and not unit_match
                and not _UNIT_TAIL_BOUNDARY.match(text, end)):
            continue
        if not (unit_match or match["suffix"] or match["percent"] or prefix or attached_half
                or compose and re.match(rf"{RANGE_CONNECTOR}{_COUNT}", text[end:])):
            if re.search(rf"(?:{_LABEL_ROLE})\s*$", text[:match.start()]) or (
                match.start() != bound_digit_at and len(match["count"]) == 1 and match["count"] in _DIGIT_CHARS
            ):
                continue
        raw_count = match["count"]
        whole = _DECIMAL_POINT.split(raw_count, maxsplit=1)[0]
        if compose and raw_count.endswith("个半") and raw_count != "个半":
            integral_part = _qualified_number(raw_count[:-2])
            value = format(Decimal(integral_part) + Decimal("0.5"), "f") if integral_part is not None else None
        else:
            value = _number(raw_count)
        if value is None:
            continue
        unit = unit_match.lastgroup if unit_match else None
        unit_source = unit_match[0] if unit_match else None
        if unit == "quarter_hour":
            unit = "minute"
            value = format(Decimal(value) * 15, "f")
        if unit == "currency":
            if compose:
                unit = currency_unit(unit_source)
            else:
                unit = unit_match[0] if re.search(NON_CNY, unit_match[0], re.IGNORECASE) else "CNY"
        elif unit == "minute_short":
            unit = "minute"
        duration = any(span.start() <= match.start() < span.end() for span in durations)
        fractional = whole != raw_count
        if any(hit.start() < match.end("count") and hit.end() > match.start("count") for hit in malformed_decimals):
            reading, value = "MALFORMED_QUANTITY", None
        elif duration and not fractional:
            reading = "DURATION"
        elif compose and _ADJACENT_HAN_DIGITS.search(whole):
            reading, value = "AMBIGUOUS_ADJACENT_DIGITS", None
        elif _READING_COLLOQUIAL.fullmatch(whole):
            reading = "COLLOQUIAL_ELLIPSIS"
            if fractional:
                value = None
        else:
            reading = "DURATION" if duration else "LITERAL"
        if match["suffix"] or match["percent"]:
            unit = "tenth" if match["suffix"] == "成" else "percent"
            token = "suffix" if match["suffix"] else "percent"
            unit_source = match[token]
            unit_start = match.start(token)
        unit_anchor = source_anchor(unit_source, unit_start, raw_sha256) if unit_source else None
        unit_evidence = []
        if prefix:
            prefix_source = prefix[0].rstrip()
            prefix_anchor = source_anchor(prefix_source, prefix.start(), raw_sha256)
            prefix_unit = currency_unit(prefix_source)
            unit_evidence.append(prefix_anchor)
            if unit_anchor:
                unit_evidence.append(unit_anchor)
                if unit != prefix_unit:
                    unit, reading = None, "AMBIGUOUS_UNIT"
            else:
                unit, unit_source, unit_anchor = prefix_unit, prefix_source, prefix_anchor
        elif compose and unit_match and unit_match.lastgroup == "currency" and unit_anchor:
            unit_evidence.append(unit_anchor)
        if attached_half:
            unit = previous["unit"]
        periods = next((scopes for start, end, scopes in segments if start <= match.start() < end), ())
        scope_component = compose and any(
            scope["anchor"]["span"]["start"] <= match.start() < scope["anchor"]["span"]["end"]
            for _, _, _, scope in periods
        )
        labels = {(period, scope["kind"], scope["direction"]) for _, _, period, scope in periods}
        period_label, period_scope = periods[0][2:] if len(labels) == 1 and not scope_component else (None, None)
        if compose and len(labels) > 1 and reading in {"LITERAL", "DURATION"}:
            reading = "AMBIGUOUS_PERIOD"
        candidate = {"kind": "quantity", "source": source, "span": _span(source, match.start()),
                     "reading": reading, "value": value, "unit": unit,
                     "unit_source": unit_source,
                     "unit_anchor": unit_anchor,
                     "period": period_label,
                     "period_anchor": period_scope["anchor"] if period_scope else None,
                     "authority": "NONE"}
        if compose and period_scope:
            candidate["period_scope"] = period_scope
        if scope_component:
            candidate["scope_component"] = True
        if unit_evidence:
            candidate["unit_evidence"] = unit_evidence
        if attached_half:
            candidate["attached_half"] = True
        if compose and qualify_unit_tails:
            _resolve_unit_tail(text, candidate, match.start(), raw_sha256, extended_dimensions=extended_dimensions,
                               complete_quantity_frames=complete_quantity_frames)
        if value is not None and unit in {"tenth", "percent"}:
            tenth_tail = match.groupdict().get("tenth_tail")
            if tenth_tail:
                decimal_value = Decimal(value) + Decimal(_number(tenth_tail)).scaleb(-1)
                candidate["value"] = value = format(decimal_value.normalize(), "f")
            ratio = Decimal(value).scaleb(-1 if unit == "tenth" else -2)
            candidate["ratio"] = format(ratio.normalize(), "f")
        candidates.append(candidate)
        if compose:
            occupied_end = quantity_edges(candidate)[1]
    if compose:
        quantities = [item for item in candidates if item["kind"] == "quantity"]
        for left, right in zip(quantities, quantities[1:]):
            start = max(left["span"]["end"], (left["unit_anchor"] or left)["span"]["end"])
            end = min(right["span"]["start"], (right["unit_anchor"] or right)["span"]["start"])
            if (start > end or not re.fullmatch(RANGE_CONNECTOR, text[start:end])
                    or left["unit"] not in {None, right["unit"]} or not right["unit"]
                    or left["period"] != right["period"]
                    or left["reading"] != "LITERAL" or right["reading"] != "LITERAL"):
                continue
            left_value = Decimal(left["value"])
            if left["unit"] is None and right["unit_source"] == "刻钟":
                left_value *= 15
            if left_value > Decimal(right["value"]):
                continue
            if left["unit"] is None:
                left.update({key: right[key] for key in ("unit", "unit_source", "unit_anchor")})
                left["value"] = format(left_value, "f")
                left["inferred_unit"] = True
                if right["unit"] == "percent" and right["unit_source"] != "百分之":
                    left["ratio"] = format(left_value.scaleb(-2), "f")
            begin = min(left["span"]["start"], (left["unit_anchor"] or left)["span"]["start"])
            finish = max(right["span"]["end"], (right["unit_anchor"] or right)["span"]["end"])
            interval = source_anchor(text[begin:finish], begin, raw_sha256)
            left["interval"] = right["interval"] = interval
    return sorted(candidates, key=lambda item: item["span"]["start"])[:192]


def _clause_obligations(clause, content, start, subject, scope, reference, candidates, exception, guard, *,
                        hours_issue=None, duty_start=0, legacy_refusal=True):
    """Audit obligation signals in raw text before depending on candidate availability."""
    if _RETRACTION.search(content):
        item = occurrence(clause, start, field="constraint", subject=subject, hard=True,
                          condition=guard, reason="VERIFY_REVISION", reference=reference)
        return [{**item, "revision": "retract"}]
    if scope == "previous":
        return []
    candidate_bounds = [item for item in candidates if item["field"] in BOUND_FIELDS | {"deadline"}
                        and not item["subject"] and item["kind"] != "estimate"]
    operator = comparison(content)
    joint = is_joint(content)
    money = bool(re.search(rf"{_COST}|{_INCOME}|{PARKING}|{RENT}", content))
    night = bool(re.search(NIGHT, content))
    quantity_metric = money or bool(re.search(rf"{_ONSITE}|{_HOUR}", content))
    if quantity_metric and comparison_modality(content) == "PREFERENCE" and not reference:
        return []
    externally_scoped_deadline = reference and re.search(r"最晚|截止|到期", content) and re.search(
        _DEADLINE_CONTEXT, content)
    monetary_bound = money and bool(re.search(r"预算|上限|下限", content) or operator)
    explicit_duty = _HARD_SIGNAL.search(content, duty_start) or has_prohibition(content, duty_start)
    hard = bool(candidate_bounds or joint and not subject or monetary_bound and not subject
                or explicit_duty and (not subject or reference and not night)
                or subject and content.startswith(("我", "本人")) and explicit_duty
                or legacy_refusal and scope == "conditional" and _CONDITIONAL_REFUSAL.search(content)
                or externally_scoped_deadline
                or not subject and operator and re.search(rf"{_ONSITE}|{_HOUR}|{_BOUND_SIGNAL.pattern}", content))
    if re.search(_PHRASE_NEGATED, content) and not candidate_bounds and not monetary_bound and not joint:
        hard = False
    field = next((item["field"] for item in candidate_bounds), None)
    if not field and joint:
        field = "rent_parking_max" if re.search(_JOINT_PAIR, content) else "joint_constraint"
    if not field and night:
        field = "night_shift_required" if subject else "night_shift_max"
    if not field and externally_scoped_deadline:
        field = "deadline"
    if not field and monetary_bound:
        base = "income" if re.search(_INCOME, content) else "cost"
        field = _BOUND_DIRECTION[base][int(not operator or operator.startswith("<"))]
    if not field and money and re.search(PARKING, content):
        field = "parking_monthly"
    if not field and money and re.search(RENT, content):
        field = "rent_monthly"
    if not field and money:
        field = "income" if re.search(_INCOME, content) else "cost"
    explicit_unknown = _MISSING_EVIDENCE.search(content)
    if not field:
        field = "constraint" if hard else "unresolved" if explicit_unknown else None
    if field is None:
        if reference and (_GOAL.search(content) or _PREF.search(content) or re.search(_DEADLINE_CONTEXT, content)):
            return [occurrence(clause, start, field="attribution", subject=subject, hard=False,
                               reason="VERIFY_SUBJECT", reference=reference)]
        return []

    reason = None
    matches = candidate_bounds
    condition = guard if scope == "conditional" else None
    if explicit_unknown and field == "parking_monthly":
        reason = "VERIFY_PARKING"
    elif reference or _OPTION_REFERENCE.search(content) and not subject or (
        subject and hard and content.startswith(("我", "本人"))
    ):
        reason = "VERIFY_SCHEDULE" if night and subject else "VERIFY_SUBJECT"
    elif explicit_unknown:
        reason = "MISSING_EVIDENCE"
    elif operator == "UNKNOWN" or hard and _UNSUPPORTED_LOGIC.search(content) and not condition:
        reason = "VERIFY_EXPRESSION"
    elif scope == "conditional" and hard:
        if exception and candidate_bounds and {c["field"] for c in candidate_bounds} <= {"onsite_max", "move_allowed"}:
            matches = [exception]
        else:
            reason = "VERIFY_CONDITION"
    elif joint and not re.search(_JOINT_PAIR, content):
        reason = "VERIFY_JOINT"
    elif quantity_metric and re.search(_COUNT, content):
        if money:
            reason = monetary_scope(content, monthly=joint or field in {"rent_monthly", "parking_monthly"})
        if not reason and field in {"income", "income_min", "income_max"} and income_basis(content) is None:
            reason = "VERIFY_INCOME_BASIS"
        if not money:
            reason = reason or hours_issue
        reason = reason or quantity_scope_issue(content, one_time=field in {"cost_min", "cost_max"})
    if not reason and hard and not matches:
        reason = "VERIFY_JOINT" if joint else "VERIFY_BOUND"
    if not reason and night and not any(c["field"] == field for c in candidates):
        reason = "VERIFY_SCHEDULE"
    if not hard and not reason:
        return []
    repair = None
    if hard and not subject and not condition and operator in {"<", ">", "<=", ">="} and (
        reason == "VERIFY_CURRENCY" and not re.search(NON_CNY, content, re.IGNORECASE)
        or reason == "VERIFY_PERIOD" and field == "rent_parking_max" and not re.search(NON_MONTHLY, content)
    ):
        amounts = list(re.finditer(_COUNT, content))
        if len(amounts) == 1 and (value := _qualified_number(amounts[0][0])) is not None:
            repair = {"field": field, "subject": "", "value": value, "operator": operator}
    return [occurrence(clause, start, field=field, subject=subject, hard=hard, operator=operator,
                       condition=condition, reason=reason, matches=matches, reference=reference,
                       repair=repair)]


def _budget_alternative(sentence: str) -> tuple[re.Match, int] | None:
    """Find an alternative and the start of its first non-branch continuation."""
    end = len(sentence)
    if match := _BUDGET_ALTERNATIVE.fullmatch(sentence):
        return match, end

    clauses = list(_parts(sentence, ",，"))
    # An optional guard, a budget, and the first branch occupy at most three clauses.
    for index, (clause, offset) in enumerate(clauses[:3]):
        if match := _BUDGET_ALTERNATIVE.fullmatch(sentence[:offset + len(clause)]):
            continuation = next((pos for branch, pos in clauses[index + 1:]
                                 if not _BUDGET_OR_BRANCH.match(branch)), end)
            return match, continuation

    for index, (clause, offset) in enumerate(clauses[:2]):
        head = sentence[:offset + len(clause)]
        match = _NUMERIC_BUDGET_HEAD.match(head)
        if not match or (match["bound"] and comparison(match["bound"]) not in {"<", "<="}):
            continue
        marker = _BUDGET_PAIRED_BRANCH if match["paired"] else _BUDGET_OR_BRANCH
        inline = head[match.end():].strip()
        branch_index = index if inline else index + 1
        if branch_index < len(clauses) and marker.match(inline or clauses[branch_index][0]):
            continuation = next((pos for branch, pos in clauses[branch_index + 1:] if not marker.match(branch)), end)
            return match, continuation
    return None


class _BudgetScope(NamedTuple):
    actor: dict | None = None
    guard: dict | None = None
    inherited_polarity: str | None = None


def _leading_budget_scope(sentence, start, clauses, index, digest, other_attribution):
    condition = dict(_condition_relations(sentence, start, clauses, digest)).get(index)
    actor = reported_guard = None
    for clause, offset in clauses[:index]:
        if _REPORT_RESET.match(clause):
            actor = reported_guard = None
        if _GUARD_OPENERS.match(clause):
            continue
        attribution = external_attribution(clause) or other_attribution(clause)
        report = _BUDGET_LEADING_REPORT.match(clause)
        reporter = attribution if attribution and attribution["cue"] in REPORTING_CUES else report
        if reporter:
            actor = source_anchor(reporter["actor"], start + offset + reporter.start("actor"), digest)
            reported_guard = None
            if report and _GUARD_OPENERS.match(clause[report.end():]):
                reported_guard = source_anchor(clause, start + offset, digest)
    if condition:
        return _BudgetScope(actor, condition["guard"], condition["polarity"])
    return _BudgetScope(actor, reported_guard, "when_true" if reported_guard else None)


def _budget_match_anchor(match, group, start, digest):
    value = match[group]
    return source_anchor(value, start + match.start(group), digest) if value else None


def _budget_sentence_spans(text: str, digest: str, other_attribution, report_sources):
    """Keep a budget alternative together unless its continuation states an independent budget."""
    for sentence, start in _parts(text, _SENTENCE_ENDS):
        if "预算" not in sentence:
            yield sentence, start, None
            continue
        detected = _budget_alternative(sentence)
        leading_scope = _BudgetScope()
        if detected is None:
            clauses = list(_parts(sentence, ",，"))
            for index, (clause, offset) in enumerate(clauses[1:], 1):
                if "预算" in clause and (detected := _budget_alternative(sentence[offset:])):
                    leading_scope = _leading_budget_scope(sentence, start, clauses, index, digest, other_attribution)
                    yield sentence[:offset].rstrip()[:-1].rstrip(), start, None
                    sentence, start = sentence[offset:], start + offset
                    break
        if detected is None:
            yield sentence, start, None
            continue
        match, offset = detected
        scope = _BudgetScope(
            _budget_match_anchor(match, "actor", start, digest) or leading_scope.actor,
            leading_scope.guard or _budget_match_anchor(match, "condition", start, digest),
            leading_scope.inherited_polarity,
        )
        continuation = sentence[offset:]
        reset = _INDEPENDENT_BUDGET.fullmatch(continuation)
        leaves_report = (start in report_sources and bool(continuation)
                         and start + offset not in report_sources)
        if leaves_report or (not scope.guard and reset and (not reset["bound"] or comparison(reset["bound"]) in {"<", "<="})):
            yield sentence[:offset].rstrip()[:-1].rstrip(), start, scope
            yield continuation, start + offset, None
        else:
            yield sentence, start, scope


def interpret(text: str, focus: str | None = None, *, known_options: Iterable[str] = (), compose=False,
              raw_sha256: str | None = None) -> dict:
    """Extract exact-source candidates. The conversation layer confirms or rejects them."""
    from .decision_cognition import (
        METRICS, VERSION, adjacent_qualifiers, attribution_head, compose_clause, condition_qualifier,
        dependent_source_qualifier, leading_source_qualifier, other_attribution,
    )

    # The host may mask a span in place while keeping the original message's identity.
    raw_sha256 = raw_sha256 or sha256(text.encode("utf-8")).hexdigest()
    quantities = _lexical_candidates(text, raw_sha256, compose=compose, qualify_unit_tails=compose,
                                     extended_dimensions=compose)
    documentary_sources, documentary_headers = _documentary_complements(text) if compose else ({}, set())
    report_sources = {**documentary_sources, **_reported_complements(text, documentary_sources)} if compose else {}
    documentary_anchors = {source[1] for source in documentary_sources.values()}
    clock_separators = _clock_separators(quantities)
    frames = []
    nested_guard_candidates = []
    field, _, focus_subject = (focus or "").partition(":")
    focus_subject = focus_subject.strip()
    sentence_spans = list(_budget_sentence_spans(text, raw_sha256, other_attribution, report_sources) if compose else
                          ((sentence, start, None) for sentence, start in _parts(text, _SENTENCE_ENDS)))
    options = _options([part for sentence, start, alternative in sentence_spans if alternative is None
                        and not (compose and _OPTION_EXAMPLE_SUFFIX.search(sentence))
                        for part in _personal_choice_segments(sentence, start, clock_separators, report_sources)],
                       field, clock_separators)
    option_order = tuple(dict.fromkeys((*known_options, *options)))
    aliases = _option_aliases(option_order)
    contextual_focus = ((field, focus_subject) if compose and field in METRICS
                        and focus_subject in option_order and len(sentence_spans) == 1
                        and len(_clauses(sentence_spans[0][0])) == 1 else None)
    claims = []
    claim_candidates = []
    obligations = []
    relations = []
    edits = []
    references = []
    previous_seen = False
    for sentence_index, (sentence, start, alternative) in enumerate(sentence_spans):
        if alternative is not None:
            actor, guard, inherited_polarity = alternative
            reporter = _report_source_for_span(report_sources, start, start + len(sentence)) or report_sources.get(start)
            if reporter:
                actor = source_anchor(reporter[0], reporter[1], raw_sha256)
            target = source_anchor(sentence, start, raw_sha256)
            reason = "VERIFY_EXPRESSION"
            if actor and start not in documentary_headers:
                reason = "VERIFY_SUBJECT"
                scope = "DOCUMENTARY_BASIS" if reporter and reporter[1] in documentary_anchors else "REPORTED_COMPLEMENT"
                relations.append({
                    "kind": "attribution", "authority": "NONE", "applicability": "UNKNOWN",
                    "actor": actor, "target": target, **({"scope": scope} if reporter else {}),
                })
            elif guard:
                reason = "VERIFY_CONDITION"
            if guard and inherited_polarity:
                relations.append(_condition_link(guard, target, inherited_polarity))
            obligations.append(occurrence(sentence, start, field="constraint", subject=actor["source"] if reporter else "",
                                          hard=not reporter,
                                          condition=guard["source"] if guard else None, reason=reason,
                                          reference=actor["source"] if actor else None))
            continue
        inquiry = compose and text[start + len(sentence):].lstrip().startswith(("？", "?"))
        sentence_claims = []
        raw_clauses = []
        hours_issues = {}
        clause_spans = list(_documentary_clauses(sentence) if documentary_sources else _parts(sentence, ",，"))
        clauses = [clause for clause, _ in clause_spans]
        preceding_duration_qualifier = None
        following_duration_qualifier = None
        if compose and sentence_index:
            prefix, prefix_start, alternative_scope = sentence_spans[sentence_index - 1]
            if (alternative_scope is None and len(_clauses(prefix)) == 1
                    and (leading_source_qualifier(prefix)
                         or _NESTED_GUARD.fullmatch(prefix) and not _BRANCH_MARKER.search(prefix))):
                preceding_duration_qualifier = source_anchor(prefix, prefix_start, raw_sha256)
        if compose and sentence_index + 1 < len(sentence_spans):
            suffix, suffix_start, _ = sentence_spans[sentence_index + 1]
            first_clause = next(_parts(suffix, ",，"), None)
            if first_clause and dependent_source_qualifier(first_clause[0]):
                following_duration_qualifier = source_anchor(first_clause[0], suffix_start + first_clause[1], raw_sha256)
        condition_links = dict(_condition_relations(sentence, start, clause_spans, raw_sha256))
        if (compose and not inquiry and len(clauses) == 3 and not _SAMPLE_SUFFIX.search(clauses[2])
                and all(_NESTED_GUARD.fullmatch(clause) for clause in clauses[:2])):
            link = condition_links.get(2)
            if link and link["guard"]["span"]["start"] == start + clause_spans[1][1] and link["guard"]["source"] == clauses[1]:
                nested_guard_candidates.append({
                    "outer": source_anchor(clauses[0], start + clause_spans[0][1], raw_sha256),
                    "inner": link["guard"],
                    "authority": "NONE",
                })
        if compose:
            necessary_guards = set()
            for index, link in condition_links.items():
                trigger, response = link["guard"]["source"], link["target"]["source"]
                unless_necessary = trigger.startswith("除非") and re.match(r"(?:我们|我|本人)?才", response)
                consequence_else = response.startswith(ELSE_MARKERS)
                if not consequence_else and (unless_necessary or trigger.startswith(("只有", "前提是"))):
                    link["guard_role"] = "NECESSARY"
                    link["polarity"] = "when_true"
                    necessary_guards.add(link["guard"]["id"])
                elif consequence_else and link["guard"]["id"] in necessary_guards:
                    link["polarity"] = "when_false"
                if index + 1 < len(clause_spans):
                    following, offset = clause_spans[index + 1]
                    next_span = following, start + offset
                else:
                    next_span = sentence_spans[sentence_index + 1][:2] if sentence_index + 1 < len(sentence_spans) else None
                if next_span and (qualification := condition_qualifier(next_span[0])):
                    link["qualification"] = {**source_anchor(*next_span, raw_sha256), "reading": qualification}
        if clauses and not condition_links and sentence_index + 1 < len(sentence_spans):
            suffix, suffix_start, _ = sentence_spans[sentence_index + 1]
            target, target_start = clause_spans[-1]
            if (_SUFFIX_GUARD.fullmatch(suffix) and len(_clauses(suffix)) == 1
                    and (comparison(target) or _HARD_SIGNAL.search(target))):
                condition_links[len(clauses) - 1] = _condition_link(
                    source_anchor(suffix, suffix_start, raw_sha256),
                    source_anchor(target, start + target_start, raw_sha256),
                )
        conditional_start = _conditional_start(clauses)
        if condition_links:
            first_link_start = min(
                anchor["span"]["start"] - start for relation in condition_links.values()
                for anchor in (relation["guard"], relation["target"])
            )
            conditional_start = min(
                conditional_start,
                next(i for i, (clause, pos) in enumerate(clause_spans) if pos <= first_link_start < pos + len(clause)),
            )
        relations.extend(condition_links.values())
        subject = ""
        carried_actor = None
        if compose and condition_links and sentence_index:
            preceding, preceding_start, _ = sentence_spans[sentence_index - 1]
            if report := attribution_head(preceding):
                carried_actor = source_anchor(report["actor"], preceding_start + report.start("actor"), raw_sha256)
        inferred_focus = field
        correction_pending = False
        previous_branch = None
        question_modals = {}
        for index, (clause, pos) in enumerate(clause_spans):
            conditional = index >= conditional_start
            branch = condition_links.get(index)
            branch_scope = (branch["guard"]["id"], branch["polarity"]) if branch else None
            if index == conditional_start or branch_scope and branch_scope != previous_branch:
                subject = ""
            previous_branch = branch_scope
            target = branch["target"] if branch else None
            # The bounded relocation projection still needs both measurements from its source.
            if target and not _SIMPLE_RELOCATION_EXCEPTION.fullmatch(clause):
                subject_clause, subject_start = target["source"], target["span"]["start"]
            else:
                subject_clause, subject_start = clause, start + pos
            explicit, content = _subject(subject_clause, aliases, subject_start, clock_separators)
            content_start = subject_start + len(subject_clause) - len(content)
            if explicit:
                subject = explicit
            elif content.startswith(("我", "自己", "我们", "个人", "现阶段", "不过我", "但我", "预算总额", "预算上限")):
                subject = ""
            scoped = "conditional" if conditional else ""
            correction = not conditional and bool(re.search(_CORRECTION, clause))
            replacement = correction_pending and re.search(_REPLACEMENT, clause)
            if not scoped:
                if correction or (_historical(clause) and not re.search(_REVISION, clause)):
                    scoped = "previous"
                elif replacement or re.search(_REVISION, clause) or (
                    previous_seen and re.search(r"现在|目前|而今", clause)
                ):
                    scoped = "revision"
            correction_pending = correction or bool(re.search(r"^(?:更正一下|修正一下|之前说错了)$", clause))
            source = sentence if conditional or replacement or (subject and not explicit) else clause
            actual_subject = subject
            if not actual_subject and focus_subject and field in _MEASUREMENT_FIELDS and not re.search(
                r"另一|别的|新方案|其它|其他|至于", clause
            ):
                actual_subject = focus_subject
            if _REPORT_RESET.match(clause):
                carried_actor = None
            attribution = external_attribution(content) or (
                other_attribution(content, before_guard=index + 1 == conditional_start) if compose else None)
            reporter = _report_source_for_span(report_sources, start + pos, start + pos + len(clause))
            actor = source_anchor(reporter[0], reporter[1], raw_sha256) if reporter else carried_actor
            if attribution and not reporter:
                actor_start = content_start + attribution.start("actor")
                actor = source_anchor(attribution["actor"], actor_start, raw_sha256)
                if attribution["cue"] in REPORTING_CUES or compose and attribution["cue"] == "预估":
                    carried_actor = actor
            reference = scope_reference(content) or (actor["source"] if actor else None)
            question = inquiry_modal(content, content_start, raw_sha256) if compose else None
            counterfactual = compose and branch and COUNTERFACTUAL_CUE.search(branch["guard"]["source"])
            if question:
                question_modals[index] = question
            clause_anchor = source_anchor(clause, start + pos, raw_sha256)
            if actor and start + pos not in documentary_headers:
                scope = "DOCUMENTARY_BASIS" if reporter and reporter[1] in documentary_anchors else "REPORTED_COMPLEMENT"
                document = documentary_sources.get(start + pos)
                if document and scope != "DOCUMENTARY_BASIS":
                    relations.append({"kind": "attribution", "actor": source_anchor(*document[:2], raw_sha256),
                                      "target": clause_anchor, "authority": "NONE", "applicability": "UNKNOWN",
                                      "scope": "DOCUMENTARY_BASIS"})
                relations.append({"kind": "attribution", "actor": actor, "target": clause_anchor,
                                  "authority": "NONE", "applicability": "UNKNOWN",
                                  **({"scope": scope} if reporter else {})})
            edit = None
            if marker := _EDIT_MARKER.search(content):
                marker_pos = content_start + marker.start()
                edit = {"operation": marker.lastgroup,
                              "marker": source_anchor(marker[0], marker_pos, raw_sha256),
                              "target": clause_anchor, "authority": "NONE",
                              "status": "UNRESOLVED_TARGET"}
                edits.append(edit)
            elif compose and not actor and not question and not counterfactual:
                # A restricted domain or a repudiated earlier assertion is evidence
                # for review. Never infer a correction from a new quotation alone.
                scope_marker = _SCOPE_ONLY.search(content)
                discovery = re.match(r"(?:刚|新近)(?:发现|查明|确认)", content)
                repudiated = any(
                    re.search(r"(?:先前|前面|之前|原来).+(?:不对|有误|错了)$", rest)
                    for rest in clauses[index+1:])
                cue = scope_marker or (discovery if repudiated else None)
                if cue and (not conditional or scope_marker and re.search("要求|约束|底线", content)):
                    marker_text = cue[0] if not scope_marker else cue[0][:cue.start("scope")-cue.start()]
                    edits.append(dict(operation="replace", status="UNRESOLVED_TARGET",
                                      marker=source_anchor(marker_text, content_start+cue.start(), raw_sha256),
                                      target=clause_anchor, authority="NONE", review_only=True))
            unresolved_reference = _OPTION_REFERENCE.match(content)
            if unresolved_reference and not explicit:
                actual_subject = ""
                word = unresolved_reference[0]
                candidates = list(option_order)
                if word in {"前者", "后者"} and len(option_order) == 2:
                    candidates = [option_order[0 if word == "前者" else 1]]
                references.append({"anchor": source_anchor(word, content_start, raw_sha256),
                                   "possible_targets": candidates, "authority": "NONE", "outside": True})
            local = []
            hours_issue = None
            if compose:
                following = clauses[index + 1] if index + 1 < len(clauses) else ""
                if not following and sentence_index + 1 < len(sentence_spans):
                    following = sentence_spans[sentence_index + 1][0]
                hours_issue = _weekly_hours_issue(content, following)
                if hours_issue:
                    hours_issues[index] = hours_issue
            if not (reference or unresolved_reference or question or counterfactual
                    or branch and branch.get("qualification")):
                if is_joint(content):
                    if joint := _joint_claim(content, actual_subject, source, scoped):
                        local.append(joint)
                    numeric = []
                else:
                    numeric_focus = "" if compose and scoped == "revision" and "步行上限" in content else inferred_focus
                    numeric = [] if re.search(PARKING, content) else _numeric_claims(
                        content, actual_subject, source, scoped, numeric_focus, hours_issue=hours_issue)
                    local.extend(numeric)
                    local.extend(_components(content, actual_subject, source, scoped))
                if numeric:
                    inferred_focus = numeric[-1]["field"]
                if move := _move_claim(content, actual_subject, source, scoped):
                    local.append(move)
                if night := _night_claim(content, actual_subject, source, scoped):
                    local.append(night)
                local.extend(_narrative(content, source, scoped, actual_subject))
                if (comparison_modality(content) == "PREFERENCE" and re.search(_COUNT, content)
                        and re.search(rf"{_COST}|{_INCOME}|{_ONSITE}|{_HOUR}", content)
                        and not any(item["field"] == "preference" for item in local)):
                    local.append(_claim(scoped or "preference", "preference", actual_subject, content, "", source))
            sentence_claims.extend(local)
            raw_clauses.append((clause, content, start + pos, actual_subject, scoped, reference, local,
                                actor, edit, bool(unresolved_reference and not explicit), content_start, bool(explicit)))
            if scoped == "previous":
                previous_seen = True
        exception = None
        guard = None
        if conditional_start < len(clauses):
            scope_text = sentence[raw_clauses[conditional_start][2] - start:]
            guard = re.split(r"[,，]|(?=我?(?:就|则|才|那么|否则))", scope_text, maxsplit=1)[0] or scope_text
            branch = [item for item in sentence_claims if item["kind"] == "conditional"]
            onsite = {item["value"] for item in branch if item["field"] == "onsite_max"}
            can_move = any(item["field"] == "move_allowed" and item["value"] == "yes" for item in branch)
            if len(onsite) == 1 and can_move and _SIMPLE_RELOCATION_EXCEPTION.fullmatch(scope_text):
                exception = _claim(
                    "conditional", "move_if_onsite_max", "", next(iter(onsite)), "days/week", scope_text,
                )
                sentence_claims.append(exception)
        qualifiers = adjacent_qualifiers([(row[0], row[2], row[-1]) for row in raw_clauses], raw_sha256) if compose else {}
        for index, raw_clause in enumerate(raw_clauses):
            actor, edit, ambiguous, content_start, _ = raw_clause[-5:]
            effective_guard = condition_links[index]["guard"]["source"] if index in condition_links else guard
            question = question_modals.get(index)
            duty_start = question["span"]["end"] - content_start if question else 0
            counterfactual = compose and effective_guard and COUNTERFACTUAL_CUE.search(effective_guard)
            unbound_refusal = index not in condition_links and not (inquiry or question or actor or raw_clause[5])
            qualified = condition_links.get(index, {}).get("qualification")
            extracted = [] if counterfactual or qualified else _clause_obligations(
                *raw_clause[:7], exception, effective_guard, hours_issue=hours_issues.get(index),
                duty_start=duty_start, legacy_refusal=not compose or unbound_refusal,
            )
            if compose:
                clause, content, clause_start, subject, scope, reference, local = raw_clause[:7]
                if (comparison_modality(content) == "PREFERENCE" and not reference and not scope
                        and not _UNSUPPORTED_LOGIC.search(content)):
                    extracted = [item for item in extracted if not
                                 (item["field"] == "constraint" and item["reason"] == "VERIFY_BOUND")]
                frame, proposal, extra = compose_clause(
                    clause, content, clause_start, content_start, subject, scope, reference, actor,
                    condition_links.get(index), edit,
                    quantities, extracted, raw_sha256,
                    ambiguous_subject=ambiguous, inquiry=inquiry, question_modal=question,
                    focus=contextual_focus, qualifier=qualifiers.get(index),
                    duration_qualifier=((preceding_duration_qualifier if index == 0 else None)
                                        or (following_duration_qualifier if index == len(raw_clauses) - 1 else None)),
                )
                if frame:
                    frames.append(frame)
                if proposal:
                    sentence_claims.append(proposal)
                    raw_clause[6].append(proposal)
                if extra:
                    if proposal:
                        extracted = [item for item in extracted
                                     if not (item["field"] == "constraint" and item["reason"] == "VERIFY_BOUND")]
                    extracted.append(extra)
                if frame and (frame.get("clock") or frame.get("property")):
                    for obligation in extracted:
                        if obligation["operator"] is None and frame["operator"] is not None:
                            obligation["operator"] = frame["operator"]
            for obligation in extracted:
                if actor:
                    obligation["attribution"] = actor
                    obligation["subject"] = obligation["subject"] or actor["source"]
                    if _report_source_for_span(report_sources, raw_clause[2], raw_clause[2] + len(raw_clause[0])):
                        obligation["hard"] = False
            obligations.extend(extracted)
            for item in raw_clause[6]:
                claim_candidates.append(_claim_candidate(item, start if item["source"] == sentence
                                                         else raw_clause[2], effective_guard, raw_clause[1]))
        if exception:
            claim_candidates.append(_claim_candidate(exception, start + sentence.index(exception["source"]), guard))
        claims.extend(sentence_claims)
    for option in options:
        if not re.fullmatch(_LABEL, option) and not scope_reference(option) and not is_joint(option):
            local = _numeric_claims(option, option, option, "", "", hours_issue=_weekly_hours_issue(option) if compose else None)
            claims.extend(local)
            if local and (start := text.find(option)) >= 0:
                claim_candidates.extend(_claim_candidate(item, start) for item in local)
    if len(sentence_spans) == 1 and not relations and not references and not scope_reference(text) and not any(
        item["field"] == field for item in claims
    ):
        focused = _focus_answer(text.strip(), field, focus_subject, compose=compose)
        if focused:
            claims.append(focused)
            claim_candidates.append(_claim_candidate(focused, text.index(focused["source"])))
            if focused["field"] in BOUND_FIELDS and focused["kind"] != "estimate":
                source = focused["source"]
                reason = monetary_scope(source) if field in {"cost_min", "cost_max", "income_min", "income_max"} else None
                obligations.append(occurrence(
                    source, text.index(source), field=field, subject=focus_subject,
                    hard=True, operator=comparison(source), reason=reason, matches=[focused],
                ))
    allocation = None
    consequences = []
    dated_eligibility = []
    dated_funding = []
    if compose:
        from .decision_availability import bind_resource_availability
        from .decision_collective_allocation import allocation_obligation, collective_allocation
        from .decision_consequences import (
            consequence_obligation, dated_consequence_sources, hard_consequences, scoped_payment_deadline,
        )

        bind_resource_availability(frames, sentence_spans, raw_sha256)
        allocation = collective_allocation(text, frames, sentence_spans, raw_sha256)
        if allocation:
            obligations.append(allocation_obligation(allocation))
        consequences = hard_consequences(text, frames, raw_sha256)
        obligations.extend(map(consequence_obligation, consequences))
        dated_eligibility = dated_consequence_sources(text, frames, raw_sha256)
        dated_funding = dated_consequence_sources(text, frames, raw_sha256, funding=True)
        claims = [item for item in claims if item["field"] != "deadline" or not scoped_payment_deadline(item["source"])]
        claim_candidates = [item for item in claim_candidates
                            if item["field"] != "deadline" or not scoped_payment_deadline(item["source"])]
    deduplicated = list({tuple(item.values()): item for item in claims}.values())[:48]
    unknowns = [item for item in obligations if item["status"] == "UNKNOWN"]
    first_critical = next((item for item in unknowns if item["hard"]), None)
    first = first_critical or next(iter(unknowns), None)
    semantic = {"version": VERSION if compose else SEMANTIC_VERSION,
                "coverage": "COMPOSITIONAL_FRAMES" if compose else "BOUNDED_RULES", "outside": True,
                **({"frames": frames[:96]} if compose else {}),
                **({"hard_consequences": consequences} if consequences else {}),
                **({"dated_eligibility_sources": dated_eligibility} if dated_eligibility else {}),
                **({"dated_funding_sources": dated_funding} if dated_funding else {}),
                **({"collective_plans": allocation} if allocation and "alternatives" in allocation else
                   {"collective_allocations": [allocation]} if allocation else {}),
                **({"nested_guard_candidates": nested_guard_candidates[:96]} if nested_guard_candidates else {}),
                "span_encoding": "unicode_code_points", "raw_sha256": raw_sha256,
                "candidates": quantities,
                "claim_candidates": claim_candidates[:96],
                "relations": relations[:96], "edits": edits[:96], "references": references[:96],
                "obligations": [item for item in obligations if item["hard"] or compose and (item["subject"] or item["condition"])],
                "unknowns": unknowns,
                "clarification": CLARIFICATIONS[first["reason"]] if first else None}
    intent = "比较" + "与".join(f"「{option}」" for option in options) if len(options) >= 2 else text.strip()
    return {"domain": _domain(text), "intent": intent[:400], "options": options,
            "claims": deduplicated, "semantic": semantic}
