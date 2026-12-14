"""Source-grounded clause frames and bounded composition for the local host."""

from decimal import Decimal
import re

from .decision_quantities import exact_duration_seconds, quantity_edges, quantity_expression, quantity_value_end
from .decision_semantics import (
    ABSOLUTE_NEGATION, COMPARATORS, COUNTERFACTUAL_CUE, ELSE_MARKERS, EXACT_COMPARATORS, REPORTING_CUES,
    comparison, comparison_modality,
    has_prohibition, occurrence, scope_reference, source_anchor,
)


VERSION = "0.12.0"
# Dimension and activity identity both have to match at the native gate.
METRICS = {
    "duration_walk": ("步行时间", "minute", "分钟", "步行|走路"),
    "duration_wait": ("等待时间", "minute", "分钟", "等待|等候|排队|候车"),
    "duration_travel": ("通勤时间", "minute", "分钟", "通勤|路程耗时|路上耗时"),
    "duration_session": ("单次活动时长", "minute", "分钟", "单次时长|每场时长|单场时长"),
    "transport_distance": ("运输距离", "meter", "米", "运输距离|运送距离"),
    "parcel_mass": ("包裹重量", "gram", "克", "包裹重量|包裹质量|包裹重"),
    "accuracy": ("准确率", "ratio", "比例（0 到 1）", "准确率|准确度"),
}
# Walking also has a dedicated destination and attribution protocol. That
# protocol uses minute-based receipts for route bounds and amendments.
EXACT_DURATION_METRICS = {"duration_wait", "duration_travel", "duration_session"}
_METRIC_WORD = re.compile("|".join(f"(?P<{key}>{words})" for key, (_, _, _, words) in METRICS.items()))
_CONCEPT_WORD = re.compile(
    r"(?P<cost>预算|费用|花费|支出|成本|报价)|(?P<rent>租金|房租|月租)|(?P<parking>停车|车位)"
    r"|(?P<income>工资|月薪|薪资|收入)|(?P<hours>工时)|(?P<onsite>到岗|坐班)"
    r"|(?P<capacity>插座|名额|容量|库存|席位)|(?P<precision>精确度)"
    r"|(?P<refund>退款|退钱|退费|退不了)|(?P<delay>迟到|延误|延期)"
    r"|(?P<retention>保存|留存|保留原文)|(?P<training>训练)|(?P<deadline>截止|期限|最晚)"
)
_HARD_MODAL = re.compile(rf"必须|务必|不许|不准|严禁|得(?=在|能)|须(?=在|能|有|达到)|不得|不能|不可以|不允许|{ABSOLUTE_NEGATION}|只接受|不要|别(?=替|把|让|保存|留)")
_EPISTEMIC_MARKERS = (
    ("UNKNOWN", re.compile(r"尚未|还没|未核实|不知道|不清楚|未知|没谱")),
    ("COUNTERFACTUAL", COUNTERFACTUAL_CUE),
    ("ASSUMPTION", re.compile(r"假设|假如|如果|仅作假设")),
    ("FORECAST", re.compile(r"预计|预期|预估|预测")),
    ("ESTIMATE", re.compile(r"估计|大约|大概|大致|可能|据说|看起来|左右")),
)
_MEASUREMENT_CHALLENGE = re.compile(r"不是|并非|不对|不准|待核实|待确认|未核实|没核实|未知|不确定|撤回|重测")
_ACTION = re.compile(r"参加|报名|出发|联系|改选|换路|接受|签约|撤回|撤掉|取消|保留|申请|去|选")
_RESPONSE_TIME = r"(?:最终|最后|届时|到时候)"
_RESPONSE_HEAD = re.compile(
    rf"^(?P<connector>{'|'.join(ELSE_MARKERS)}|那么|那|则|就)?\s*{_RESPONSE_TIME}?\s*"
    rf"(?P<actor>我们|我|本人)?\s*{_RESPONSE_TIME}?\s*(?:就|则|才|也)?\s*"
)
_REFUSAL_ACTION = re.compile(rf"不(?P<action>{_ACTION.pattern}|签|做(?!作)|干|买|租|上|考虑|换)|(?P<refuse>拒绝)")
_SUBSTITUTE_ACTION = re.compile(r"改选|改用|改乘|换路")
_RESPONSE_COMPLEMENT = re.compile(r"\s*(?:不|得)(?:了|成|动|起|住|下|过|到|来)|\s*不(?:行|可以|允许)")
_RESPONSE_MOOD = re.compile(r"(?:吗|么|吧|呢|好不好|行不行)\s*$")
_RESPONSE_ALTERNATIVE = re.compile(r"或者|还是|要么|二者择一")
_REPORTING_WORDS = "|".join(sorted(REPORTING_CUES, key=lambda word: (-len(word), word)))
_REPORT_HEAD = re.compile(rf"(?P<actor>[\u4e00-\u9fff]{{1,12}}?)\s*(?P<cue>{_REPORTING_WORDS})[：:]?")
_DISCOURSE_SUBJECT = r"(?:(?:这|那)(?:些|句话|段话)?|以上)"
_REPORT_QUALIFIER = re.compile(rf"{_DISCOURSE_SUBJECT}是[\u4e00-\u9fff]{{1,12}}?(?:{_REPORTING_WORDS})的?")
_ILLUSTRATIVE_QUALIFIER = re.compile(
    rf"{_DISCOURSE_SUBJECT}(?:只|仅|不过)?是(?:一个|个|一种)?(?:例子|示例|举例|假设|设想|假定)"
)
_DURATION_DISCOURSE_TARGET = re.compile(
    r"^(?:(?:这|那|此|该)(?:条|个|项|段)?(?:数(?:字|值|据)?|值|时长|阈值|上限|下限|要求|条件|说法|句话|段话)?|以上|前述)"
)
_DURATION_DEPENDENT_SCOPE = re.compile(
    r"(?:(?:仅|只)限.+|(?:仅|只)在.+(?:时|情况下)|"
    r"(?:仅|只)?.+(?:时|情况下)(?:才|才会)?(?:适用|有效|生效)|(?:如果|若).+的话)"
)
_DURATION_DEPENDENT_SOURCE = re.compile(
    rf"(?:(?:只|仅)?(?:作|供)(?:演示|示例|举例|参考|假设)|(?:只|仅|不过)?是(?:个|一个|一种)?"
    rf"(?:例子|示例|举例|设想|假设|猜测|演示|样稿|草稿)|(?:只|仅)?(?:是)?举(?:个|一个)?例(?:子)?|"
    rf"(?:只|仅|不过)?是(?:随便)?(?:猜|估|推测)的|"
    rf"(?:先|暂时|暂且|目前)?(?:撤回|作废|取消|不生效|不算|别当真|不准(?:确)?|有误|不正确)|"
    rf"(?:(?:尚|还)?(?:没(?:有)?|未|未经)|不能|无法)(?:核实|确认|证实|查证)(?:过)?|"
    rf"(?:并)?不是(?:我|本人|我们)(?:定|设定|提出|{_REPORTING_WORDS})的|"
    rf"是[\u4e00-\u9fff]{{1,12}}?(?:{_REPORTING_WORDS}|定|设定|提出|规定|要求)的)"
)
_DURATION_FRAMING_ACTOR = re.compile(r"^(?:(?:我|我们|本人)(?:先)?|下面(?:先)?)\s*")
_DURATION_KNOWLEDGE_HEDGE = re.compile(r"据(?:我|我们|本人)(?:所知|了解|估计)")
_CHECK_QUESTION = re.compile(r"(?:对|属实|正确|这(?:样|就)对|是(?:真的|这样)|真是这样|真的)(?:吗|嗎|么|麼|呢)")
_OTHER_ACTOR = re.compile(
    r"(?P<actor>教练|司机|店主|维修店|队友|供应商|供应方|学校|承包商|同伴|工人|师傅)"
    r"(?P<cue>的|说|称|表示|要求|承诺|想|规定|预估)"
)
_SCHEDULE_CONDITIONAL_REPORT = re.compile(
    r"^(?P<actor>主持人)(?P<cue>说)(?=[^，。！？]+的话$)"
)
_SOURCE_CONNECTOR = re.compile(r"(?<![数數凭憑证證依])据|根據|按照|依照|听说|聽說|转述|轉述")
NOTICE_SOURCE = re.compile(r"(?:按|依|据).{0,12}(?:公告|通知|告知)|(?:人|长|员|方|组|机构|公司)(?:通知|告知|提议|提議)")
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
_DESTINATION_BOUND = re.compile(
    r"(?P<time_scope>工作日|周末)?(?P<scope>任何一套都)?必须离(?P<destination>(?![^步]*?(?:或|与|和|到))[\u4e00-\u9fff]{1,12}?)"
    r"(?P<mode>步行)(?P<amount>[^，,。！？!?]+?)(?P<comparison>以内|以下)"
)
_DESTINATION_EDIT_HEAD = re.compile(r"(?P<time_scope>工作日|周末)?(?P<destination>[\u4e00-\u9fff]{1,12}?)的步行上限")
_DECISION_BOUND_HEAD = re.compile(r"(?:门票|票价|费用|价格|补贴|预算)\s*[：:]?\s*")
_DECISION_BOUND_TAIL = re.compile(r"\s*(以内|以下|以上)\s*(才考虑)")
_DIRECTION = {"<": "_max", "<=": "_max", ">": "_min", ">=": "_min"}


def attribution_head(text):
    report = _REPORT_HEAD.fullmatch(text)
    return report if report and report["actor"] not in {"我", "我们", "本人"} else None


def condition_qualifier(text):
    if _REPORT_QUALIFIER.fullmatch(text):
        return "REPORTED"
    if _ILLUSTRATIVE_QUALIFIER.fullmatch(text):
        return "ASSUMPTION"
    return None


def dependent_source_qualifier(text):
    """Recognize a trailing scope or evidence predicate about the prior assertion."""
    if condition_qualifier(text):
        return True
    predicate = _DURATION_DISCOURSE_TARGET.sub("", text, count=1)
    return bool(_DURATION_DEPENDENT_SCOPE.fullmatch(predicate) or _DURATION_DEPENDENT_SOURCE.fullmatch(predicate))


def leading_source_qualifier(text):
    predicate = _DURATION_FRAMING_ACTOR.sub("", text, count=1)
    return bool(attribution_head(text) or _DURATION_KNOWLEDGE_HEDGE.fullmatch(text)
                or _DURATION_DEPENDENT_SOURCE.fullmatch(predicate))


def confirmation_question(text):
    return bool(_CHECK_QUESTION.fullmatch(text))


def other_attribution(text, *, before_guard=False):
    return (_OTHER_ACTOR.search(text) or _SCHEDULE_CONDITIONAL_REPORT.match(text)
            or (attribution_head(text) if before_guard else None))


def unresolved_source_attribution(text):
    return bool(leading_source_qualifier(text.strip()) or other_attribution(text) or _SOURCE_CONNECTOR.search(text))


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


def exact_duration_field(field):
    return field.removesuffix("_max").removesuffix("_min") in EXACT_DURATION_METRICS


def same_metric_unit(field, first, second):
    return first == second or exact_duration_field(field) and {first, second} == {"minute", "second"}


def native_measure_limit(unit):
    return 10**8 * (60 if unit == "second" else 1)


def _typed_measure(frame, content, content_start, hit, edit):
    if (frame["scope"] not in {"", "revision"} or frame["actor"] or frame["epistemic"] != "ASSERTED"
            or frame["operator"] == "UNKNOWN" or frame["modality"] == "PREFERENCE"
            or frame["ambiguous_subject"] or frame.get("qualifier")
            or edit and edit["operation"] != "replace"):
        return None
    expression = frame.get("quantity_expression")
    _, expected_unit, _, _ = METRICS[frame["concept"]]
    if not expression or not same_metric_unit(frame["concept"], expression["unit"], expected_unit):
        return None
    quanta = expression["anchor"]["span"]
    if expression["kind"] == "range" and frame["operator"]:
        return None
    if expression["period"]:
        if (hit is None or expression["period"] != "event" or frame["concept"] != "duration_session"
                or any(not hit.start() <= q["period_anchor"]["span"]["start"] - content_start
                       or not q["period_anchor"]["span"]["end"] - content_start <= hit.end()
                       for q in frame["quantities"])):
            return None
    low, high = expression["lower"], expression["upper"]
    if not 0 <= Decimal(low) <= Decimal(high) <= native_measure_limit(expression["unit"]):
        return None
    value = f"{low}..{high}" if expression["kind"] == "range" else low
    quantity_token = (quanta["start"] - content_start, quanta["end"] - content_start)
    value_end = quantity_value_end(content, content_start + len(content), frame["quantities"], offset=content_start)
    content = content[:value_end - content_start]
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
    result = {"kind": role, "field": field, "subject": subject, "value": value,
              "unit": expression["unit"], "source": frame["source"]}
    if operator:
        result["operator"] = operator
    return result


def _exact_relation(prefix):
    prefix = prefix.rstrip()
    matches = list(EXACT_COMPARATORS.finditer(prefix))
    return matches[0] if len(matches) == 1 and matches[0].end() == len(prefix) else None


def _property_relation(content, offset, expression, concept, operator, digest):
    """Capture explicitly named properties without registering them as metrics."""
    if concept:
        start, end = concept.span()
    else:
        quantity = expression["anchor"]["span"]
        before = content[:quantity["start"] - offset].rstrip()
        after = content[quantity["end"] - offset:].strip()
        if after and not (operator in _DIRECTION and _POST_BOUND.fullmatch(after)):
            return None
        comparator = COMPARATORS.search(before) or _exact_relation(before)
        if comparator and comparator.end() == len(before):
            label = re.sub(r"(?:必须|务必|应当|需要)\s*$", "", before[:comparator.start()]).strip()
        elif operator in _DIRECTION and after:
            label = re.sub(r"(?:必须|务必|应当|需要)\s*$", "", before).strip()
        else:
            label = re.sub(r"(?:为|是|[:：=＝])\s*$", "", before).strip()
            if label == before:
                return None
        if not re.fullmatch(r"[^\W\d_][\w·-]{0,39}", label):
            return None
        start = before.find(label)
        end = start + len(label)
    return {"name": source_anchor(content[start:end], offset + start, digest),
            "relation": "BOUND" if operator else "OBSERVATION", "authority": "NONE"}


def _destination_bound(content, offset, numbers, digest):
    match = _DESTINATION_BOUND.fullmatch(content)
    if not match:
        return None
    start, end = (offset + boundary for boundary in match.span("amount"))
    local = [item for item in numbers
             if start <= quantity_edges(item)[0] and quantity_edges(item)[1] <= end]
    duration = quantity_expression(match["amount"], start, local, digest)
    if (not duration or duration["unit"] != "minute" or duration["kind"] != "scalar"
            or duration["period"] or duration["anchor"]["span"] != {"start": start, "end": end}):
        return None
    return {"operator": "<=", "duration": duration, "authority": "NONE",
            **{key: source_anchor(match[key], offset + match.start(key), digest)
               for key in ("destination", "mode", "comparison", "scope", "time_scope") if match[key]}}


def _conditional_disposition(content, offset, clause_start, branch, qualifier, digest):
    """Separate a decision about an action from what the trigger asserts."""
    guard = branch["guard"]
    if branch.get("quoted_guard") or branch.get("qualification"):
        return None
    if _RESPONSE_MOOD.search(content) or _RESPONSE_ALTERNATIVE.search(content):
        return None
    if qualifier and qualifier["span"]["start"] >= branch["target"]["span"]["end"]:
        following = qualifier["source"]
        if _RESPONSE_MOOD.search(following) or scope_reference(following) or condition_qualifier(following):
            return None
    head = _RESPONSE_HEAD.match(content)
    if not (head["actor"] or head["connector"]):
        return None
    if not head["actor"] and guard["span"]["start"] >= clause_start:
        return None
    refusal = _REFUSAL_ACTION.match(content, head.end())
    substitute = _SUBSTITUTE_ACTION.match(content, head.end())
    predicate = refusal or substitute
    if not predicate or _RESPONSE_COMPLEMENT.match(content, predicate.end()):
        return None
    if refusal:
        action = refusal[refusal.lastgroup]
        action_start = refusal.start(refusal.lastgroup)
    else:
        action = substitute[0]
        action_start = substitute.start()
    return {
        "mode": "REFUSE" if refusal else "SUBSTITUTE",
        "guard": guard, "target": branch["target"], "polarity": branch["polarity"],
        "guard_role": branch.get("guard_role", "SUFFICIENT"),
        "actor": (source_anchor(head["actor"], offset + head.start("actor"), digest) if head["actor"] else None),
        "action": source_anchor(action, offset + action_start, digest), "authority": "NONE",
    }


def compose_clause(clause, content, start, offset, subject, scope, reference, actor, branch, edit,
                   quantities, prior_obligations, digest, *, ambiguous_subject=False, inquiry=False,
                   question_modal=None, focus=None, qualifier=None, duration_qualifier=None):
    """Bind independent quantity, actor, predicate, and clause scope anchors."""
    nearby = _clause_quantities(quantities, offset, offset + len(content))
    numbers = [item for item in nearby if item["kind"] == "quantity" and not item.get("scope_component")]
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
    quantity = quantity_expression(content, offset, numbers, digest, retain_rational=metric in EXACT_DURATION_METRICS)
    if quantity and "rational_bounds" in quantity:
        quantity = exact_duration_seconds(quantity)
    if metric in EXACT_DURATION_METRICS and not qualifier:
        qualifier = duration_qualifier
    if quantity:
        prefix = content[:quantity["anchor"]["span"]["start"] - offset]
        if not operator and (equality := _exact_relation(prefix)):
            operator = ("UNKNOWN" if modality == "UNKNOWN"
                        else "!=" if equality.lastgroup == "inequality" else "==")
        edge = quantity["anchor"]["span"]["end"] - offset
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
    qualification = (branch or {}).get("qualification")
    epistemic = ("REPORTED" if reference or actor else "HISTORICAL" if scope == "previous"
                 else qualification["reading"] if qualification
                 else "COUNTERFACTUAL" if branch and COUNTERFACTUAL_CUE.search(branch["guard"]["source"])
                 else "UNKNOWN" if inquiry or question_modal or modality == "UNKNOWN"
                 else next((role for role, marker in _EPISTEMIC_MARKERS if marker.search(content)), "ASSERTED"))
    disposition = (_conditional_disposition(content, offset, start, branch, qualifier, digest)
                   if branch and epistemic == "ASSERTED" and not (modality or ambiguous_subject) else None)
    duty_start = question_modal["span"]["end"] - offset if question_modal else 0
    hard = bool(disposition) or any(item["hard"] for item in prior_obligations) or (
        modality != "PREFERENCE" and epistemic != "COUNTERFACTUAL" and not qualification and (
            ((_HARD_MODAL.search(content, duty_start) or has_prohibition(content, duty_start)) and
             (not subject or actor or operator in {"==", "!="} or content.startswith(("我", "本人"))))
            or clock_edge in {">=", "<="}
            or (operator in _DIRECTION and numbers and not subject and
                (metric is not None or _EXPLICIT_CEILING.search(content)))
        )
    )
    action = _ACTION.search(content)
    if not (metric or hard or numbers or clock or branch or actor or action or edit or question_modal):
        return None, None, None
    anchor = source_anchor(clause, start, digest)
    frame = {**anchor, "concept": metric, "subject": subject, "actor": actor,
             "scope": scope, "guard": branch["guard"] if branch else None,
             "polarity": branch["polarity"] if branch else None,
             "epistemic": epistemic, "operator": operator, "modality": modality,
             "hard": hard, "quantities": numbers, "ambiguous_subject": ambiguous_subject,
             "action": action[0] if action else None, "authority": "NONE"}
    if question_modal:
        frame["inquiry_modal"] = question_modal
    if disposition:
        frame["conditional_disposition"] = disposition
    if quantity:
        frame["quantity_expression"] = quantity
        if (epistemic == "ASSERTED" and not (scope or branch or edit or qualifier or ambiguous_subject)
                and quantity["kind"] == "scalar" and quantity["unit"] == "CNY" and not quantity["period"]
                and _DECISION_BOUND_HEAD.fullmatch(clause[:quantity["anchor"]["span"]["start"] - start])
                and (bound := _DECISION_BOUND_TAIL.fullmatch(content[edge:]))
                and (operator is None or operator == (">=" if bound[1] == "以上" else "<="))):
            frame["qualified_bound"] = {
                "operator": ">=" if bound[1] == "以上" else "<=",
                "comparison": source_anchor(bound[1], offset + edge + bound.start(1), digest),
                "qualification": source_anchor(bound[2], offset + edge + bound.start(2), digest),
                "authority": "NONE",
            }
        if (not actor or concept) and (relation := _property_relation(content, offset, quantity, concept, operator, digest)):
            frame["property"] = relation
    if (metric == "duration_walk" and epistemic == "ASSERTED" and not (subject or branch or scope or edit or qualifier
            or ambiguous_subject) and content == clause
            and (route := _destination_bound(content, offset, numbers, digest))):
        frame["destination_bound"] = route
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
    elif (subject and metric in METRICS and not (reference or actor or branch or inquiry or question_modal or ambiguous_subject)
          and scope in {"", "revision"} and (_MEASUREMENT_CHALLENGE.search(content) or edit)):
        frame["challenges_measurement"] = True
    if proposal and frame["hard"]:
        extra = occurrence(clause, start, field=proposal["field"], subject="", hard=True,
                           operator=operator, matches=[proposal])
    elif disposition and not any(item["hard"] and item["condition"] == branch["guard"]["source"]
                                 for item in prior_obligations):
        extra = occurrence(clause, start, field="conditional_disposition", subject=subject, hard=True,
                           condition=branch["guard"]["source"], reason="VERIFY_CONDITION")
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


def _edit_context(frame):
    from .decision_structured_language import _PREFACE, _TEMPORAL

    source = frame["source"].removeprefix(frame["subject"]).lstrip("：: ")
    source = _PREFACE.sub("", source, count=1)
    lead = _TEMPORAL.match(source)
    horizon = lead[0].strip() if lead and not lead[0].startswith("每") else ""
    guard = frame["guard"]
    qualifier = frame.get("qualifier")
    scope = (guard["source"] if guard else "", frame["polarity"] if guard else None,
             qualifier["source"] if qualifier else "", horizon)
    period = (frame.get("quantity_expression") or {}).get("period")
    return scope, period


def link_edits(turn, prior_turns, inactive):
    """A unique scoped antecedent is a suggestion, with no write authority."""
    prior = []
    for previous in prior_turns:
        prior.extend({**frame, "source_revision": previous["raw_turn"]["revision"]}
                     for frame in previous.get("frames", ()) if frame["scope"] != "previous"
                     and ((frame.get("quantity_expression") or {}).get("period_scope") or {}).get("reading")
                     != "REJECTED_BOUND"
                     and (previous["raw_turn"]["revision"], frame["source"], frame.get("native_field"))
                     not in inactive)
    by_anchor = {(frame["span"]["start"], frame["span"]["end"]): frame for frame in turn["frames"]}
    conditioned = {condition["target"]["id"] for condition in turn.get("walk_revision_conditions", ())}
    for edit in turn["edits"]:
        if edit.get("review_only"):
            continue
        target = edit["target"]
        if target["id"] in conditioned:
            continue
        current = by_anchor.get((target["span"]["start"], target["span"]["end"]))
        if not current or current["actor"] or current["epistemic"] != "ASSERTED":
            continue
        marker = edit["marker"]["span"]
        label = target["source"][:marker["start"] - target["span"]["start"]].rstrip("这项先")
        if route := _DESTINATION_EDIT_HEAD.fullmatch(label):
            if edit["operation"] != "replace" or current["guard"] or current.get("qualifier") or current["subject"]:
                continue
            duration = current.get("quantity_expression")
            if (not duration or duration["kind"] != "scalar" or duration["unit"] != "minute" or duration["period"]
                    or duration["anchor"]["source"] != target["source"][marker["end"] - target["span"]["start"]:].strip()):
                continue
            destination = route["destination"]
            matches = [old for old in prior if old.get("destination_bound", {}).get("destination", {}).get("source")
                       == destination]
            time_scope = route["time_scope"]
            if time_scope:
                matches = [old for old in matches if
                           old["destination_bound"].get("time_scope", {}).get("source") == time_scope]
            if len(matches) == 1 and bool(matches[0]["destination_bound"].get("time_scope")) == bool(time_scope):
                [previous] = matches
                digest = turn["raw_sha256"]
                turn.setdefault("destination_edit_candidates", []).append({
                    **{key: source_anchor(route[key], target["span"]["start"] + route.start(key), digest)
                       for key in ("destination", "time_scope") if route[key]},
                    "duration": duration,
                    "target": target,
                    "prior_frame_id": previous["id"],
                    "prior_source_revision": previous["source_revision"],
                    "authority": "NONE",
                })
            continue
        candidates = [old for old in prior if old["subject"] == current["subject"]
                      and "destination_bound" not in old and not old["actor"] and old["epistemic"] == "ASSERTED"]
        if current["concept"]:
            candidates = [old for old in candidates if old["concept"] == current["concept"]
                          and old["hard"] == current["hard"]
                          and (not current.get("native_field") or
                               old.get("native_field") == current["native_field"])]
        else:
            candidates = [old for old in candidates if len(label) >= 3 and label in old["source"]]
        scope, period = _edit_context(current)
        aligned = []
        for old in candidates:
            old_scope, old_period = _edit_context(old)
            if old_scope == scope and (period is None or old_period is None or period == old_period):
                aligned.append(old)
        if candidates and not aligned:
            edit.update(status="UNRESOLVED_TARGET", review_reason="SCOPE_MISMATCH")
        distinct = {}
        for item in aligned:
            key = (item["native_field"], item["subject"], item["source"]) if item.get("native_field") else item["id"]
            distinct.setdefault(key, item)
        candidates = list(distinct.values())
        if len(candidates) == 1:
            edit.update(status="PROPOSED_TARGET", prior_ids=[candidates[0]["id"]],
                        prior_source_revision=candidates[0]["source_revision"])
        elif candidates:
            edit.update(status="AMBIGUOUS_TARGET", possible_targets=[
                {"id": item["id"], "source_revision": item["source_revision"]} for item in candidates[-8:]])
