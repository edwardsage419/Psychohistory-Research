"""Ground preliminary distributive arithmetic in a shared resource and its recipients."""

from decimal import Decimal
import re

from .decision_availability import _referential_qualifier, _resource_reading
from .decision_language import _CALENDAR_PERIOD, _COUNT, _GUARD_OPENERS, _NESTED_GUARD, _SUFFIX_GUARD, _parts, _qualified_number
from .decision_semantics import occurrence, source_anchor


_CLASSIFIER = "组|家|队|批|户|处|个|位|项"
_ACTIVITY = "照顾|陪护|布置|准备材料|准备|处理|修复|制作|安排|培训"
_NEED = "需要|需|要|待|得"
_RECIPIENT_HEAD = (
    "老人|长辈|孩子|居民|住户|家庭|家属|志愿者|工人|队员|组员|员工|学员|学生|团队|班组|"
    "展厅|门店|场地|场馆|仓库|展品|物料|样品|任务|工作|项目|活动"
)
_RECIPIENT_NOUN = re.compile(_RECIPIENT_HEAD)
_GROUP = (rf"(?P<count>{_COUNT})\s*(?P<classifier>{_CLASSIFIER})\s*"
          rf"(?P<group>(?P<modifier>[\u4e00-\u9fff]{{0,8}}?)(?:{_RECIPIENT_HEAD}))")
_GROUP_FORMS = (
    re.compile(rf"(?:有)?{_GROUP}\s*(?:都|均)?(?:{_NEED})\s*(?P<activity>{_ACTIVITY})"),
    re.compile(rf"(?:我|本人)?(?:{_NEED})\s*(?P<activity>{_ACTIVITY})\s*{_GROUP}"),
    re.compile(rf"(?:我|本人)?(?:{_NEED})\s*(?:为|给)\s*{_GROUP}\s*(?P<activity>{_ACTIVITY})"),
)
_DISTRIBUTION = re.compile(
    rf"(?:先|预先|暂时|暂且)?\s*(?:给|为)?\s*(?:各(?P<each>{_CLASSIFIER})?|每(?P<per>{_CLASSIFIER}))"
    r"\s*(?:预留|留|分配|安排)\s*"
)
_ALTERNATIVE_RECIPIENT = re.compile(r"方案|备选|候选|挑选|中选|只选|择一|替代|或")
_EXTRA_GROUP = re.compile(rf"{_COUNT}(?:{_CLASSIFIER})")
_TASK_QUALIFIER = re.compile(r"只|仅|不|没|未|别|无需|可能|也许|大概|据说|听说|说|称|表示|转述|假设|假如|如果|"
                             r"部分|一半|之一|选|其中|当中|谁|哪|是否|能否|去年|明年|(?:无|免|吗|么|呢|吧)$")
_QUESTION = re.compile(r"(?:行不行|可行吗|可以吗|够不够)$")
_SEPARATE = re.compile(r"(?:另外|另行|分开|单独)(?:再)?(?:算(?:一下)?|计算|核对)(?:这项分配|初始预留)?")
_DEFERRED_CHOICE = re.compile(r"(?:到时候|届时|之后|到时)看(?:谁|哪[\u4e00-\u9fff]{1,8})(?:更|较|比较)?需要")
_TRANSFER = re.compile(r"再(?:挪动|挪|调换|重新分配)\s*")


def _grounded_pieces(sentences):
    return [(clause, start + relative, alternative)
            for sentence, start, alternative in sentences
            for clause, relative in _parts(sentence, ",，", protect_groups=True)]


def collective_allocation(text, frames, sentences, digest):
    from .decision_cognition import dependent_source_qualifier
    from .decision_relational_predicates import _REPORT_HEADER, _REPORT_OWNERSHIP

    pieces = _grounded_pieces(sentences)
    separation = None
    if pieces:
        opening, offset, scope = pieces[0]
        if (not scope and _SEPARATE.fullmatch(opening)
                and text[offset + len(opening):].lstrip().startswith(("。", "."))):
            separation = source_anchor(opening, offset, digest)
            pieces = pieces[1:]
    if len(pieces) < 3:
        return None
    (group_text, group_start, group_scope), (supply_text, supply_start, supply_scope), (
        demand_text, demand_start, demand_scope,
    ) = pieces[:3]
    if group_scope or supply_scope or demand_scope or text[group_start + len(group_text):].lstrip().startswith(("？", "?")):
        return None
    group = next((match for grammar in _GROUP_FORMS if (match := grammar.fullmatch(group_text))), None)
    if group is None or _RECIPIENT_NOUN.search(group["modifier"]) or any(pattern.search(group["group"])
                            for pattern in (_ALTERNATIVE_RECIPIENT, _EXTRA_GROUP, _TASK_QUALIFIER, _CALENDAR_PERIOD,
                                            _GUARD_OPENERS)):
        return None
    count = _qualified_number(group["count"])
    if count is None or not count.isdigit() or not 2 <= int(count) <= 96:
        return None
    count = int(count)
    by_span = {(frame["span"]["start"], frame["span"]["end"]): frame for frame in frames}
    supply = by_span.get((supply_start, supply_start + len(supply_text)))
    demand = by_span.get((demand_start, demand_start + len(demand_text)))
    if supply is None or demand is None or any(frame["actor"] or frame["guard"] or frame["scope"] or frame["subject"]
                                                for frame in (supply, demand)):
        return None
    if supply["epistemic"] != "ASSERTED" or demand["epistemic"] not in {"ASSERTED", "UNKNOWN"}:
        return None
    supply_quantity = supply.get("quantity_expression")
    demand_quantity = demand.get("quantity_expression")
    if not supply_quantity or not demand_quantity or demand_quantity["kind"] != "scalar":
        return None
    available = _resource_reading(supply_text, supply_start, supply_quantity, digest, "")
    if not available or supply_quantity["unit"] != demand_quantity["unit"] or demand_quantity["period"] is not None:
        return None
    if available["period"]["anchor"]["source"].startswith("这") and available["period"]["cycle"] not in {"week", "month"}:
        return None
    value_span = demand_quantity["anchor"]["span"]
    predicate = _DISTRIBUTION.fullmatch(demand_text, 0, value_span["start"] - demand_start)
    if predicate is None or (predicate["each"] or predicate["per"] or group["classifier"]) != group["classifier"]:
        return None
    suffix = _QUESTION.sub("", demand_text[value_span["end"] - demand_start:].strip()).strip()
    if suffix and suffix != available["resource"]["source"]:
        return None
    tail = pieces[3:]
    if any(alternative or dependent_source_qualifier(following) or _referential_qualifier(following)
           or _NESTED_GUARD.fullmatch(following) or _SUFFIX_GUARD.fullmatch(following)
           or _REPORT_HEADER.fullmatch(following) or _REPORT_OWNERSHIP.fullmatch(following)
           for following, _, alternative in tail):
        return None
    if tail:
        if len(tail) != 2 or not _DEFERRED_CHOICE.fullmatch(tail[0][0]):
            return None
        follow, start, _ = tail[1]
        frame = by_span.get((start, start + len(follow)))
        qty = frame.get("quantity_expression") if frame else None
        if (not qty or qty["kind"] != "scalar" or qty["unit"] != supply_quantity["unit"] or qty["period"] is not None
                or not _TRANSFER.fullmatch(follow, 0, qty["anchor"]["span"]["start"] - start)):
            return None
        follow_tail = follow[qty["anchor"]["span"]["end"] - start:].strip()
        if not _QUESTION.fullmatch(follow_tail):
            return None
    each, limit = Decimal(demand_quantity["lower"]), Decimal(supply_quantity["lower"])
    if not 0 <= each <= 10**12 or not 0 <= limit <= 10**12:
        return None
    total = count * each
    sources = {
        "recipients": source_anchor(group_text, group_start, digest),
        "count": source_anchor(group["count"], group_start + group.start("count"), digest),
        "activity": source_anchor(group["activity"], group_start + group.start("activity"), digest),
        "supply": source_anchor(supply_text, supply_start, digest),
        "resource": available["resource"], "period": available["period"]["anchor"],
        "limit": supply_quantity["anchor"], "per_recipient": demand_quantity["anchor"],
        "allocation": source_anchor(demand_text, demand_start, digest),
    }
    if separation:
        sources["separate_request"] = separation
    result = "WITHIN_DECLARED_LIMIT" if total <= limit else "EXCEEDS_DECLARED_LIMIT"
    return {
        "sources": sources, "count": count, "unit": supply_quantity["unit"],
        "per_recipient": format(each.normalize(), "f"), "total": format(total.normalize(), "f"),
        "limit": format(limit.normalize(), "f"), "operator": "<=", "result": result,
        "period": available["period"], "authority": "NONE",
        **({"followup": source_anchor(tail[1][0], tail[1][1], digest)} if tail else {}),
    }


def allocation_obligation(reading):
    source = reading["sources"]["supply"]
    return occurrence(source["source"], source["span"]["start"], field="collective_resource_capacity", subject="",
                      hard=True, operator="<=", reason="VERIFY_PERIOD")
