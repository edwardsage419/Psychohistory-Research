"""Compose grounded quantity expressions independently of their decision field."""

from decimal import Decimal
from fractions import Fraction
import re
from unicodedata import normalize

from .decision_semantics import source_anchor


RANGE_CONNECTOR = r"\s*(?:到|至|[-~～—－])\s*"
POSTFIX_QUANTITY_BOUND = re.compile(
    r"\s*(?:就是|是|为|作为|作)?(?:(?P<upper>封顶|上限)|(?P<lower>下限))(?:为准)?\s*(?=$|[。！？!?，,；;])"
)
# The canonical units match the mathematical gate. Calendar days and months
# remain distinct from elapsed time, and money never crosses currencies here.
_SCALES = {
    "hour": ("minute", Fraction(60)),
    "minute": ("minute", Fraction(1)),
    "second": ("minute", Fraction(1, 60)),
    "kilometer": ("meter", Fraction(1000)),
    "meter": ("meter", Fraction(1)),
    "decimeter": ("meter", Fraction(1, 10)),
    "centimeter": ("meter", Fraction(1, 100)),
    "millimeter": ("meter", Fraction(1, 1000)),
    "kilogram": ("gram", Fraction(1000)),
    "gram": ("gram", Fraction(1)),
    "liter": ("liter", Fraction(1)),
    "milliliter": ("liter", Fraction(1, 1000)),
    "percent": ("ratio", Fraction(1, 100)),
    "tenth": ("ratio", Fraction(1, 10)),
}
_COMPOUND_UNITS = {"minute", "meter", "gram", "liter"}
_COUNT_UNITS = {"次": "count", "个": "item", "人": "person", "套": "set"}
_SIGN_PREFIX = re.compile(r"[-−﹣－+＋负正]\s*$")
_CURRENCY_NAMES = {
    "CNY": "人民币 人民幣 RMB 元 块 块钱 ¥",
    "USD": "美元 美金",
    "HKD": "港元 港币 港幣",
    "TWD": "台币 台幣 新台币 新臺幣 新台幣 新臺币",
    "JPY": "日元 日圆 日圓 日币 日幣",
    "EUR": "欧元 歐元 €",
    "GBP": "英镑 英鎊 £",
    "AUD": "澳元 澳币 澳幣",
    "SGD": "新元 新币 新幣",
    "CAD": "加元 加币 加幣",
    "THB": "泰元 泰币 泰幣 泰铢 泰銖 ฿",
    "KRW": "韩元 韩币 韩幣 韓元 韓币 韓幣 ₩",
    "RUB": "卢布 ₽",
    "VND": "越南盾",
    "INR": "₹",
    "MYR": "林吉特 马币",
    "CHF": "瑞士法郎",
}
_CURRENCY_ALIASES = {name: code for code, names in _CURRENCY_NAMES.items() for name in names.split()}
_AMBIGUOUS_CURRENCY = {"$", "比索", "卢比"}


def currency_unit(source):
    normalized = normalize("NFKC", source).upper()
    return _CURRENCY_ALIASES.get(normalized, normalized)


def money_is_ambiguous(unit):
    return unit in _AMBIGUOUS_CURRENCY


def unit_scale(unit):
    """Return the canonical basis and exact ratio for a recognized unit."""
    return _SCALES.get(unit, (unit, Fraction(1)))


def quantity_edges(candidate):
    sources = [candidate]
    if candidate.get("unit_anchor") and not candidate.get("inferred_unit"):
        sources.append(candidate["unit_anchor"])
    sources.extend(candidate.get("unit_evidence", ()))
    return min(item["span"]["start"] for item in sources), max(item["span"]["end"] for item in sources)


def quantity_value_end(text, end, quantities, *, offset=0):
    """Keep a terminal period outside a recognized compact quantity."""
    if quantities and text[end - offset - 1:end - offset] == ".":
        last = quantities[-1]
        if last.get("tail_anchor") and quantity_edges(last)[1] == end - 1:
            return end - 1
    return end


def _decimal_string(value):
    """Keep finite base-ten results; a repeating rational cannot reach the gate."""
    denominator = value.denominator
    for places in range(9):
        numerator = value.numerator * 10**places
        if numerator % denominator == 0:
            return format(Decimal(numerator // denominator).scaleb(-places), "f")
    return None


def exact_duration_seconds(expression):
    """Use decimal seconds when the same elapsed duration repeats in minutes."""
    bounds = expression["rational_bounds"]
    low = _decimal_string(Fraction(*bounds["lower"]) * 60)
    high = _decimal_string(Fraction(*bounds["upper"]) * 60)
    if low is None or high is None:
        return None
    return {key: value for key, value in expression.items() if key != "rational_bounds"} | {
        "unit": "second", "lower": low, "upper": high,
    }


def _endpoint(items, gaps):
    if not items or any(gap.strip() for gap in gaps):
        return None
    terms = []
    for item in items:
        unit = item["unit"]
        if unit == "count":
            unit = _COUNT_UNITS.get(item["unit_source"], unit)
        canonical, scale = unit_scale(unit)
        value = Fraction(item["value"])
        if unit == "minute" and item["unit_source"] == "刻钟":
            scale = Fraction(15)
            value /= scale
        terms.append((canonical, scale, value, item.get("attached_half", False)))
    canonical = terms[0][0]
    if not canonical or any(term[0] != canonical for term in terms):
        return None
    if len(terms) > 1:
        if canonical not in _COMPOUND_UNITS:
            return None
        for earlier, later in zip(terms, terms[1:]):
            _, factor, number, _ = earlier
            _, next_factor, next_number, attached_half = later
            if number.denominator != 1:
                return None
            if attached_half and next_factor == factor:
                continue
            if next_factor >= factor or next_number * next_factor >= factor:
                return None
    return canonical, sum(scale * value for _, scale, value, _ in terms)


def quantity_expression(content, offset, numbers, digest, *, retain_rational=False):
    """Resolve a scalar, adjacent mixed-unit compound, or ordered range.

    Each endpoint is interpreted in its own units before comparison. Conversion
    is rational until decimal representation is checked at the policy boundary.
    """
    if not numbers or any(item["reading"] not in {"LITERAL", "DURATION"} or item["value"] is None
                          or money_is_ambiguous(item["unit"]) for item in numbers):
        return None
    periods = {item["period"] for item in numbers}
    if len(periods) != 1:
        return None
    edges = [quantity_edges(item) for item in numbers]
    if _SIGN_PREFIX.search(content[:edges[0][0] - offset]):
        return None
    if any(left[1] > right[0] for left, right in zip(edges, edges[1:])):
        return None
    gaps = [content[left[1] - offset:right[0] - offset] for left, right in zip(edges, edges[1:])]
    ranges = [index for index, gap in enumerate(gaps) if re.fullmatch(RANGE_CONNECTOR, gap)]
    if len(ranges) > 1:
        return None
    if ranges:
        split = ranges[0] + 1
        left, right = numbers[:split], numbers[split:]
        if len(left) == 1 and not left[0]["unit"] and len(right) == 1 and right[0]["unit"]:
            # A single trailing unit can describe both scalar endpoints.
            left = [{**left[0], "unit": right[0]["unit"]}]
        first = _endpoint(left, gaps[:split - 1])
        last = _endpoint(right, gaps[split:])
        if not first or not last or first[0] != last[0] or first[1] > last[1]:
            return None
        unit, low = first
        _, high = last
        kind = "range"
    else:
        endpoint = _endpoint(numbers, gaps)
        if not endpoint:
            return None
        unit, low = endpoint
        high = low
        kind = "compound" if len(numbers) > 1 else "scalar"
    lower, upper = _decimal_string(low), _decimal_string(high)
    rational = lower is None or upper is None
    if (rational and not (retain_rational and unit == "minute")
            or unit == "ratio" and not 0 <= low <= high <= 1):
        return None
    start, end = edges[0][0], edges[-1][1]
    if start < offset or end > offset + len(content):
        return None
    expression = {"kind": kind, "anchor": source_anchor(content[start - offset:end - offset], start, digest),
                  "unit": unit, "lower": lower, "upper": upper, "period": periods.pop(), "authority": "NONE"}
    if scope := numbers[0].get("period_scope"):
        expression["period_scope"] = scope
    if rational:
        expression["rational_bounds"] = {"lower": [low.numerator, low.denominator],
                                         "upper": [high.numerator, high.denominator]}
    return expression
