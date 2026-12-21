"""Source-grounded clause frames and bounded composition for the local host."""

from decimal import Decimal
import re

from .decision_semantics import comparison, comparison_modality, occurrence, source_anchor


VERSION = "0.10.0"
# Dimension and activity identity both have to match at the native gate.
METRICS = {
    "duration_walk": ("步行时间", "minute", "分钟", "步行|走路"),
    "duration_wait": ("等待时间", "minute", "分钟", "等待|等候|排队|候车"),
    "duration_travel": ("通勤时间", "minute", "分钟", "通勤|路程耗时|路上耗时"),
    "duration_session": ("单次活动时长", "minute", "分钟", "单次时长|每场时长|单场时长"),
    "accuracy": ("准确率", "ratio", "比例（0 到 1）", "准确率|准确度"),
}
_METRIC_WORD = re.compile("|".join(f"(?P<{key}>{words})" for key, (_, _, _, words) in METRICS.items()))
_CONCEPT_WORD = re.compile(
    r"(?P<cost>预算|费用|花费|支出|成本|报价)|(?P<rent>租金|房租|月租)|(?P<parking>停车|车位)"
    r"|(?P<income>工资|月薪|薪资|收入)|(?P<hours>工时)|(?P<onsite>到岗|坐班)"
    r"|(?P<capacity>插座|名额|容量|库存|席位)|(?P<precision>精确度)"
    r"|(?P<refund>退款|退钱|退费|退不了)|(?P<delay>迟到|延误|延期)"
    r"|(?P<retention>保存|留存|保留原文)|(?P<training>训练)|(?P<deadline>截止|期限|最晚)"
)
_HARD_MODAL = re.compile(r"必须|务必|得(?=在|能)|须(?=在|能|有|达到)|不得|不能|不可以|不允许|绝不|只接受|不要|别(?=替|把|让|保存|留)")
_EPISTEMIC_MARKERS = (
    ("UNKNOWN", re.compile(r"尚未|还没|未核实|不知道|不清楚|未知|没谱")),
    ("COUNTERFACTUAL", re.compile(r"本来会|假如当初|如果当初|要是当时")),
    ("ASSUMPTION", re.compile(r"假设|假如|如果|仅作假设")),
    ("FORECAST", re.compile(r"预计|预期|预估|预测")),
    ("ESTIMATE", re.compile(r"估计|大约|大概|大致|可能|据说|看起来|左右")),
)
_MEASUREMENT_CHALLENGE = re.compile(r"不是|并非|不对|不准|待核实|待确认|未核实|没核实|未知|不确定|撤回|重测")
_ACTION = re.compile(r"参加|报名|出发|联系|改选|换路|接受|签约|撤回|撤掉|取消|保留|申请|去|选")
_OTHER_ACTOR = re.compile(
    r"(?P<actor>教练|司机|店主|维修店|队友|供应商|供应方|学校|承包商|同伴|工人|师傅)"
    r"(?P<cue>的|说|称|表示|要求|承诺|想|规定|预估)"
)
_INDEPENDENT_CONTINUATION = re.compile(r"(?:其他|其它|其余)(?:的)?(?:条件|要求|方案)?(?:不变|保留|照旧)")

# Closed projection grammar. Tokens can compose in any order, but any
# residual event/time/attribution text makes the frame descriptive only.
_GLUE = re.compile(
    r"单次|所需|所花|时间|耗时|用时|时长|需要|花费|花|用|为|是|要|得|的|我|本人|在|"
    r"可接受|能接受|硬约束|底线|必须|务必|最多|至多|顶多|不超过|不得超过|不能超过|别超过|不要超过|"
    r"不高于|不大于|上限|封顶|低于|少于|小于|不到|不足|高于|大于|超过|多于|"
    r"至少|最少|最低|不低于|不能低于|不得低于|下限|改为|改成|调整为|更正为|"
    r"以内|以下|以上|内|超过|[：:\s]"
)
_EXPLICIT_CEILING = re.compile(r"上限|最多|至多|顶多|封顶|只能|可接受|能接受")
_COMPARISON_SYMBOL = re.compile(r"[<>＜＞≤≥=＝]+")
_SYMBOLS = re.compile(r"[<>＜＞](?:[=＝])?|[≤≥]")
_POST_BOUND = re.compile(r"^\s*(以内|以下|以上|内)(?:\s|$)")
_TIME_FACTOR = {"minute": Decimal(1), "hour": Decimal(60)}
_DIRECTION = {"<": "_max", "<=": "_max", ">": "_min", ">=": "_min"}


def other_attribution(text):
    return _OTHER_ACTOR.search(text)


def adjacent_qualifiers(clauses, digest):
    """An unlabelled continuation can restrict the preceding assertion."""
    qualifiers = {}
    anchor = None
    for index in range(len(clauses) - 1, -1, -1):
        clause, start, explicit_option = clauses[index]
        if anchor:
            qualifiers[index] = anchor
        if explicit_option:
            anchor = None
        elif not _INDEPENDENT_CONTINUATION.fullmatch(clause):
            anchor = source_anchor(clause, start, digest)
    for index in range(1, len(clauses)):
        if not clauses[index][2] and index not in qualifiers:
            previous, start, _ = clauses[index - 1]
            qualifiers[index] = source_anchor(previous, start, digest)
    return qualifiers


def _clause_quantities(quantities, start, end):
    return [q for q in quantities if start <= q["span"]["start"] and q["span"]["end"] <= end]


def _typed_measure(frame, content, content_start, hit, edit):
    if (frame["scope"] not in {"", "revision"} or frame["actor"] or frame["epistemic"] != "ASSERTED"
            or frame["operator"] == "UNKNOWN" or frame["modality"] == "PREFERENCE"
            or frame["ambiguous_subject"] or frame.get("qualifier")
            or edit and edit["operation"] != "replace"):
        return None
    quantities = frame["quantities"]
    if len(quantities) == 2:
        interval = quantities[0].get("interval")
        if not interval or interval != quantities[1].get("interval") or frame["operator"]:
            return None
        quanta = interval["span"]
    elif len(quantities) == 1:
        q = quantities[0]
        if q.get("interval") or not q["unit_anchor"]:
            return None
        anchor = q["unit_anchor"]["span"]
        quanta = {"start": min(q["span"]["start"], anchor["start"]),
                  "end": max(q["span"]["end"], anchor["end"])}
    else:
        return None
    _, expected_unit, _, _ = METRICS[frame["concept"]]
    converted = []
    for q in quantities:
        unit = q["unit"]
        period = q["period_anchor"]
        same_metric_period = (hit is not None and q["period"] == "event" and frame["concept"] == "duration_session" and period
                              and hit.start() <= period["span"]["start"] - content_start
                              and period["span"]["end"] - content_start <= hit.end())
        if q["reading"] not in {"LITERAL", "DURATION"} or (period and not same_metric_period):
            return None
        number = Decimal(q["value"])
        if expected_unit == "ratio":
            if "ratio" not in q or not 0 <= Decimal(q["ratio"]) <= 1:
                return None
            value = Decimal(q["ratio"])
        elif unit in _TIME_FACTOR:
            value = number * _TIME_FACTOR[unit]
        elif unit == "second" and number.scaleb(-number.as_tuple().exponent) % 3 == 0:
            value = number / 60
        else:
            return None
        if not 0 <= value <= 10**8 or value.normalize().as_tuple().exponent < -8:
            return None
        converted.append(format(value.normalize(), "f"))
    quantity_token = (quanta["start"] - content_start, quanta["end"] - content_start)
    if hit is None:
        # An elliptical answer must consist entirely of the quantity still requested.
        if quantity_token != (0, len(content)):
            return None
    else:
        tokens = sorted(((hit.start(), hit.end()), quantity_token))
        if tokens[0][1] > tokens[1][0]:
            return None
        residue = content[:tokens[0][0]] + " " + content[tokens[0][1]:tokens[1][0]] + " " + content[tokens[1][1]:]
        symbols = _COMPARISON_SYMBOL.findall(residue)
        if symbols and (len(symbols) != 1 or not _SYMBOLS.fullmatch(symbols[0])
                        or frame["operator"] not in _DIRECTION):
            return None
        if _GLUE.sub("", _COMPARISON_SYMBOL.sub("", residue)):
            return None
    subject = frame["subject"]
    operator = frame["operator"]
    if subject and not operator and not frame["hard"]:
        role, field = ("revision" if edit else "measurement"), frame["concept"]
    elif not subject and frame["hard"] and operator in _DIRECTION and (
        _HARD_MODAL.search(content) or _EXPLICIT_CEILING.search(content)
        or re.search(r"至少|最少|最低|下限", content)
    ):
        role = "revision" if edit else "constraint" if operator.endswith("=") else "strict_constraint"
        field = frame["concept"] + _DIRECTION[operator]
    else:
        return None
    result = {"kind": role, "field": field, "subject": subject, "value": "..".join(converted),
              "unit": expected_unit, "source": frame["source"]}
    if operator:
        result["operator"] = operator
    return result


def compose_clause(clause, content, start, offset, subject, scope, reference, actor, branch, edit,
                   quantities, prior_obligations, digest, *, ambiguous_subject=False, inquiry=False, focus=None, qualifier=None):
    """Bind independent quantity, actor, predicate, and clause scope anchors."""
    nearby = _clause_quantities(quantities, offset, offset + len(content))
    numbers = [item for item in nearby if item["kind"] == "quantity"]
    clocks = [item for item in nearby if item["kind"] == "clock"]
    clock = clocks[0] if len(clocks) == 1 else None
    native = list(_METRIC_WORD.finditer(content))
    concept = next(iter(native), None) or _CONCEPT_WORD.search(content)
    metric = concept.lastgroup if concept else None
    focused = focus and not metric and not subject and not branch and not edit and not ambiguous_subject
    if focused:
        metric, subject = focus
    modality = comparison_modality(content)
    operator = comparison(content)
    if len(numbers) == 1 and numbers[0].get("unit_anchor"):
        edge = max(numbers[0]["span"]["end"], numbers[0]["unit_anchor"]["span"]["end"]) - offset
        if 0 < edge <= len(content) and (suffix := _POST_BOUND.match(content[edge:])):
            operator = "UNKNOWN" if operator else (">=" if suffix[1] == "以上" else "<=")
    clock_edge = None
    if clock and not operator:
        prefix = content[:clock["span"]["start"] - offset]
        if re.search(r"最早\s*$", prefix):
            clock_edge = ">="
        elif re.search(r"最晚\s*$", prefix):
            clock_edge = "<="
        elif clock["edge"]:
            clock_edge = "<" if clock["edge"].endswith("前") else ">"
        operator = clock_edge
    hard = any(item["hard"] for item in prior_obligations) or (
        modality != "PREFERENCE" and (
            (bool(_HARD_MODAL.search(content)) and
             (not subject or actor or content.startswith(("我", "本人"))))
            or clock_edge in {">=", "<="}
            or (operator in _DIRECTION and numbers and not subject and
                (metric is not None or _EXPLICIT_CEILING.search(content)))
        )
    )
    epistemic = ("REPORTED" if reference or actor else "HISTORICAL" if scope == "previous"
                 else "UNKNOWN" if inquiry or modality == "UNKNOWN"
                 else next((role for role, marker in _EPISTEMIC_MARKERS if marker.search(content)), "ASSERTED"))
    action = _ACTION.search(content)
    if not (metric or hard or numbers or clock or branch or actor or action or edit):
        return None, None, None
    anchor = source_anchor(clause, start, digest)
    frame = {**anchor, "concept": metric, "subject": subject, "actor": actor,
             "scope": scope, "guard": branch["guard"] if branch else None,
             "polarity": branch["polarity"] if branch else None,
             "epistemic": epistemic, "operator": operator, "modality": modality,
             "hard": hard, "quantities": numbers, "ambiguous_subject": ambiguous_subject,
             "action": action[0] if action else None, "authority": "NONE"}
    if qualifier:
        frame["qualifier"] = qualifier
    proposal = (_typed_measure(frame, content, offset, native[0] if native else None, edit)
                if len(native) == 1 or focused else None)
    if focused and proposal:
        frame["subject_binding"] = "PENDING_QUESTION"
    if focused and not proposal:
        frame["subject"], frame["concept"] = "", None
    if clock:
        frame["clock"] = clock
    if proposal:
        frame["native_field"] = proposal["field"]
    elif (subject and metric in METRICS and not (reference or actor or branch or inquiry or ambiguous_subject)
          and scope in {"", "revision"} and (_MEASUREMENT_CHALLENGE.search(content) or edit)):
        frame["challenges_measurement"] = True
    if proposal and frame["hard"]:
        extra = occurrence(clause, start, field=proposal["field"], subject="", hard=True,
                           operator=operator, matches=[proposal])
    elif (hard or branch or actor) and not any(item["hard"] or item["condition"]
                                               for item in prior_obligations):
        reason = ("VERIFY_SUBJECT" if actor or ambiguous_subject else "VERIFY_CONDITION" if branch
                  else "VERIFY_PERIOD" if clock else "VERIFY_EXPRESSION" if operator == "UNKNOWN" else "VERIFY_BOUND")
        extra = occurrence(clause, start, field=metric or ("constraint" if hard else "scope"),
                           subject=subject or (actor["source"] if actor else ""), hard=hard,
                           operator=operator, condition=branch["guard"]["source"] if branch else None,
                           reason=reason, reference=reference)
    else:
        extra = None
    return frame, proposal, extra


def link_edits(turn, prior_turns, inactive):
    """A unique scoped antecedent is a suggestion, with no write authority."""
    prior = []
    for previous in prior_turns:
        prior.extend({**frame, "source_revision": previous["raw_turn"]["revision"]}
                     for frame in previous.get("frames", ()) if frame["scope"] != "previous"
                     and (previous["raw_turn"]["revision"], frame["source"], frame.get("native_field"))
                     not in inactive)
    by_anchor = {(frame["span"]["start"], frame["span"]["end"]): frame for frame in turn["frames"]}
    for edit in turn["edits"]:
        target = edit["target"]
        current = by_anchor.get((target["span"]["start"], target["span"]["end"]))
        if not current or current["actor"] or current["epistemic"] != "ASSERTED":
            continue
        marker = edit["marker"]["span"]
        label = target["source"][:marker["start"] - target["span"]["start"]].rstrip("这项先")
        candidates = [old for old in prior if old["subject"] == current["subject"]
                      and not old["actor"] and old["epistemic"] == "ASSERTED"
                      and (not old["guard"] or current["guard"] and
                           old["guard"]["source"] == current["guard"]["source"]
                           and old["polarity"] == current["polarity"])]
        if current["concept"]:
            candidates = [old for old in candidates if old["concept"] == current["concept"]
                          and old["hard"] == current["hard"]
                          and (not current.get("native_field") or
                               old.get("native_field") == current["native_field"])]
        else:
            candidates = [old for old in candidates if len(label) >= 3 and label in old["source"]]
        distinct = {}
        for item in candidates:
            key = (item["native_field"], item["subject"], item["source"]) if item.get("native_field") else item["id"]
            distinct.setdefault(key, item)
        candidates = list(distinct.values())
        if len(candidates) == 1:
            edit.update(status="PROPOSED_TARGET", prior_ids=[candidates[0]["id"]],
                        prior_source_revision=candidates[0]["source_revision"])
        elif candidates:
            edit.update(status="AMBIGUOUS_TARGET", possible_targets=[
                {"id": item["id"], "source_revision": item["source_revision"]} for item in candidates[-8:]])
