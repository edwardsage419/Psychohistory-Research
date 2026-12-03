"""Bounded rule contracts for source obligations and typed measurements."""

import re
from hashlib import sha256
from unicodedata import normalize


SEMANTIC_VERSION = "0.9.0"
CONFIRMED = {"USER_CONFIRMED", "EXTERNALLY_VERIFIED"}
BOUND_FIELDS = {
    "cost_max", "cost_min", "income_max", "income_min", "hours_max", "hours_min",
    "onsite_max", "onsite_min", "move_allowed", "move_if_onsite_max",
    "rent_parking_max", "night_shift_max",
}
NUMERIC_BOUND_FIELDS = BOUND_FIELDS - {"move_allowed", "move_if_onsite_max", "night_shift_max"}
CLAIM_KEYS = ("kind", "field", "subject", "value", "unit", "source")
CNY = r"人民币|(?<![A-Za-z])(?:CNY|RMB)(?![A-Za-z])|[¥￥]|(?<![美韩港澳日欧台泰加新])元|块钱?"
NON_CNY = (
    r"美金|美元|港[元币幣]|台[币幣]|新[台臺][币幣]|日[元圆圓币幣]|欧元|歐元|英[镑鎊]|"
    r"澳[元币幣]|[新加泰韩韓][元币幣]|卢布|泰铢|泰銖|越南盾|比索|卢比|林吉特|马币|瑞士法郎|"
    r"(?<![A-Za-z])(?:USD|AUD|HKD|SGD|CAD|EUR|GBP|JPY|TWD|KRW|CHF|THB|INR|RUB|"
    r"VND|MYR|NZD|PHP|SAR|AED|BRL|MXN|ZAR|IDR|NOK|DKK|SEK|BTC)(?![A-Za-z])|[$＄€£₩₽₹฿]"
)
NON_MONTHLY = (
    r"每\s*(?:个\s*)?(?:天|日|小时|钟头|周|星期|礼拜|年|季度?|次|晚|夜)|"
    r"按\s*(?:天|日|小时|钟头|周|星期|礼拜|年|季度?|次|晚|夜)|"
    r"[\/／]\s*(?:天|日|小时|钟头|周|星期|礼拜|年|季度?|次|晚|夜)|"
    r"\d\s*(?:天|小时|周|年|季)(?:结算|一付|收费)|周租|日租|年租|季租|年薪|"
    r"(?:每|按)\s*(?:人|位|户|件|平方米|公里)|[／/]\s*(?:人|位|户|件|平方米|公里)|人均|单价"
)
MONTH = r"每个自然月|每个月|每月|按月|[\/／]\s*月|月租"
RENT = r"月房租|月租金|月租|房租|租金"
PARKING = r"停车(?:费用|费|位租金|位)?|车位(?:费|租金)?"
JOINT = r"合计|共计|总共|一共|一起|加起来|加在一起|合在一起|合并|相加|共享|共用|联合|共同|两项"
NIGHT = r"夜班|夜间班次|夜间值班"
EXTERNAL_PARTY = (
    r"(?P<actor>同事|朋友|室友|伴侣|配偶|家人|亲戚|爸妈|父母|我妈|我爸|老板|主管|雇主|客户|同学|房东|"
    r"他们|她们|他|她|对方|公司|招聘方|经纪人|中介|负责人|人事|部门|HR)"
    r"(?P<cue>的|说|听说|称|表示|承诺|转述|希望|要求|规定|告诉我|转告|认为|打算|在考虑|正在考虑|自己|"
    r"[:：]|也|不|要|能|预算|上限|底线|最晚|是否|$)"
)
_EXTERNAL_PARTY = re.compile(EXTERNAL_PARTY, re.IGNORECASE)
REPORTING_CUES = frozenset({"说", "听说", "称", "表示", "承诺", "转述", "告诉我", "转告"})
ELSE_MARKERS = ("否则", "要不然", "不然")
ABSOLUTE_NEGATION = r"(?<!拒)绝不"
COUNTERFACTUAL_CUE = re.compile(r"本来会|(?:假如|如果|要是|倘若)(?:当初|当时)")
REPORTED = r"听说|转述|据称|据说|口头(?:说|表示|承诺)|承诺|保证|宣称|计划|预计|如果|假如|假设|除非|尚未|未确认|不确定|不知道|能否|是否"
QUOTE_OR_REPORT = r"[“”‘’「」『』\"`]|据|传闻|有人说|别人说|对方称"
_DOCUMENT = r"[\w· -]{0,26}?(?:日誌|日志|記錄|记录|報告|报告|台賬|台账|清單|清单|回執|回执|憑證|凭证)"
_DOCUMENT_BASIS = re.compile(rf"(?:另外|另)?(?:按照|根据|根據|依据|依據|依照|参照|參照|按|据|據)\s*(?P<document>{_DOCUMENT})")
_DOCUMENT_INSPECTION = re.compile(rf"(?:(?:从|從)\s*(?P<view>{_DOCUMENT})\s*(?:来看|來看|看)|"
                                  rf"(?:查阅|查閱|查验|查驗)\s*(?P<inspection>{_DOCUMENT})\s*(?:可见|可見))")
_AMBIGUOUS_DOCUMENT = re.compile(r"听说|聽說|转述|轉述|传闻|傳聞|或者|还是|還是|与|與|和|及|并|並|又|不|若|如果|的|说明|說明")
_NONOBSERVATIONAL_DOCUMENT = re.compile(
    r"假设|假設|假想|模拟|模擬|仿真|虚构|虛構|虚拟|虛擬|演示|举例|舉例|示例|样例|樣例|脚本|腳本|模板|草[案稿]|"
    r"拟定|擬定|待审|待審|未经|未經|未核[实實对對]|计划|計劃|规划|規劃|预案|預案|预[测计估]|預[測計估]|"
    r"目标|目標|要求|规范|規範|预算|預算"
)
_DIRECTIVE_NEGATION = r"不可以|不允许|不应该|不要|不能|不得|不应|不可|不准|不该|切勿|请勿|严禁|禁止|别(?!的)|勿"
NEGATION = rf"{_DIRECTIVE_NEGATION}|没有|未|不"
_PREFERENCE_MODAL = re.compile(r"最好|尽量|尽可能|希望|但愿|宁可|宁愿|优先|建议|理想(?:是|为)")
_UNCERTAIN_MODAL = re.compile(
    r"不一定|未必|不见得|不需要|没必要|无须|无需|不必|不是|并非|没说|是否|能否|要不要|可能|也许|大概|估计|左右|上下|吗\s*$"
)
_PERMISSION = re.compile(
    r"(?<![不没无])(?:可以|能够|能|允许)(?:再|还)?\s*(?=超过|高于|低于|大于|小于|多于|少于|[<>＜＞≤≥])"
)
_EXPLICIT_DUTY = re.compile(rf"必须|务必|硬约束|严禁|底线|{ABSOLUTE_NEGATION}")
_MODAL_QUESTION = re.compile(
    r"^(?:请问[：:\s]*)?(?:(?:我们|我|本人)\s*)?"
    r"(?P<cue>可\s*不\s*可以|(?P<modal>可以|能够|需要|允许|应该|能|可|要|该|会|想|愿)\s*不\s*(?P=modal)|能否|是否)"
)
_PROHIBITION = re.compile("禁止")
_NEGATED_PROHIBITION = re.compile(r"(?:没有|并非|不是|不|未|无)(?:再|曾|明确|明文|明令)?\s*$")
_EARLIER_NEGATION = re.compile(rf"(?:{NEGATION}|没|无|禁止)(?:再|还|一定|需要|要)?\s*$")
_DISPLACED_NEGATION = re.compile(_DIRECTIVE_NEGATION)
COMPARATORS = re.compile(
    rf"(?:(?P<negative>{NEGATION})\s*)?(?:"
    r"(?P<ge>(?:高于|大于|多于)(?:或)?等于|至少|最少|最低|起码|下限|[>＞][=＝]|≥)"
    r"|(?P<le>(?:低于|小于|少于)(?:或)?等于|最多|至多|顶多|只能|上限|封顶|控制在|[<＜][=＝]|≤)"
    r"|(?P<gt>高于|大于|多于|超过|(?<![=＝>＞])[>＞](?![=＝>＞]))"
    r"|(?P<lt>低于|小于|少于|不到|不足|(?<![=＝<＜])[<＜](?![=＝<＜])))"
)
EXACT_COMPARATORS = re.compile(
    r"(?P<inequality>不(?:等于|恰好|正好)|[!！][=＝]|≠)"
    r"|(?P<equality>等于|(?:恰好|正好)(?:为|是)?|(?<![<>＜＞≤≥!！=＝])[=＝]{1,2}(?![=＝]))"
)
_OPERATOR = {"ge": ">=", "le": "<=", "gt": ">", "lt": "<"}
_COMPLEMENT = {"<": ">=", "<=": ">", ">": "<=", ">=": "<"}
CLARIFICATIONS = {
    "VERIFY_JOINT": "这几项需要合并计算吗？请说明共同上限以及它涵盖的项目。",
    "VERIFY_CURRENCY": "这笔金额使用哪一种币种？请把金额、币种和对应项目写在一起。",
    "VERIFY_PERIOD": "这个数值适用于哪个周期或计量范围？请把数值和对应范围写在一起。",
    "VERIFY_INCOME_BASIS": "这笔月收入按税前还是税后到手计算？",
    "VERIFY_SUBJECT": "这是谁的条件，它是否适用于你的当前决定？",
    "VERIFY_CONDITION": "这个底线什么时候生效？请说明目前已满足的条件。",
    "VERIFY_ELIGIBILITY": "哪项申请或提交受这个截止时间约束，截止时点是什么？",
    "VERIFY_FUNDING": "这笔款预计何时到账，相关支出最晚何时要支付？",
    "VERIFY_EXPRESSION": "这里同时提到了多个比较条件，请分别说明适用范围和阈值。",
    "VERIFY_SCHEDULE": "这个岗位已经核对过的当前实际排班中是否有夜班？",
    "VERIFY_BOUND": "请用一句话说明这个底线的主体、数值、单位和适用范围。",
    "VERIFY_PARKING": "停车费是多少，采用什么币种和周期？",
    "MISSING_EVIDENCE": "这项信息还缺少什么依据，或者有哪些已经核对过的信息？",
    "VERIFY_REVISION": "你要撤回哪条底线？请指出原条件和它现在是否仍适用。",
    "AWAITING_CONFIRMATION": "请确认这个底线的含义和适用范围。",
    "VERIFY_NUMBER": "请把数额写完整，以确认口语省略的位数。",
    "LIMIT_EXCEEDED": "本轮条件较多，请先单独列出最重要的底线。",
}


def comparison(text: str) -> str | None:
    """Compose one comparison and its local negation, leaving ambiguous scope open."""
    matches = list(COMPARATORS.finditer(text))
    if not matches:
        return None
    match = matches[0]
    prefix = text[:match.start()]
    if (len(matches) != 1 or comparison_modality(text) == "UNKNOWN"
            or _EARLIER_NEGATION.search(prefix) or _DISPLACED_NEGATION.search(prefix)):
        return "UNKNOWN"
    operator = _OPERATOR[match.lastgroup]
    if not match["negative"]:
        return operator
    # Degree idioms such as 不最多 and 不不足 do not establish one written relation.
    if re.fullmatch(r"[<>＜＞=＝≤≥]+|(?:高于|低于|大于|小于|多于|少于)(?:或)?等于|高于|低于|大于|小于|多于|少于|超过",
                    match[match.lastgroup]):
        return _COMPLEMENT[operator]
    return "UNKNOWN"


def comparison_modality(text: str) -> str | None:
    if _PREFERENCE_MODAL.search(text):
        return "UNKNOWN" if _EXPLICIT_DUTY.search(text) else "PREFERENCE"
    return "UNKNOWN" if _UNCERTAIN_MODAL.search(text) or _PERMISSION.search(text) else None


def inquiry_modal(text, offset, digest):
    """Recognize clause-initial modal choices without assigning a negative duty."""
    match = _MODAL_QUESTION.match(text)
    if match:
        return source_anchor(match["cue"], offset + match.start("cue"), digest)
    return None


def has_prohibition(text, start=0):
    return any(not _NEGATED_PROHIBITION.search(text, start, hit.start())
               for hit in _PROHIBITION.finditer(text, start))


def native_numeric_bound(field):
    from .decision_cognition import METRICS
    concept, _, edge = field.rpartition("_")
    return field in NUMERIC_BOUND_FIELDS or (concept in METRICS and edge in {"min", "max"})


def bound_operator(field, role, source, operator=None):
    """Read a confirmed typed bound, with a checked fallback for legacy claims."""
    direction = ">" if field.endswith("_min") else "<"
    if operator is None:
        if comparison_modality(source) is not None:
            return None
        operator = comparison(source)
        if operator is None:
            return direction if role == "strict_constraint" else direction + "="
    if operator not in {direction, direction + "="}:
        return None
    if role == "strict_constraint" and operator.endswith("="):
        return None
    if role == "constraint" and not operator.endswith("="):
        return None
    return operator


def monetary_scope(clause: str, *, monthly=False) -> str | None:
    if re.search(NON_CNY, clause, re.IGNORECASE) or not re.search(CNY, clause, re.IGNORECASE):
        return "VERIFY_CURRENCY"
    if re.search(NON_MONTHLY, clause) or (monthly and not re.search(MONTH, clause)):
        return "VERIFY_PERIOD"
    return None


def income_basis(source: str) -> str | None:
    """Return the stated monthly income basis, or None for conflicting bases."""
    gross = bool(re.search(r"税前|扣税前|应发", source))
    net = bool(re.search(r"税后|扣税后|到手|实发", source))
    if gross and net:
        return None
    return "税前" if gross else "税后" if net else ""


def is_joint(clause: str) -> bool:
    return bool(
        re.search(JOINT, clause) and re.search(r"预算|上限|总额|总价|费用|花费|容量|少于|不超过|最多|至多", clause)
        or re.search(r"联合约束|共同上限", clause)
        or re.search(RENT, clause) and re.search(PARKING, clause)
    )


def scope_reference(text: str) -> str | None:
    match = external_attribution(text)
    if match:
        return match[0]
    # The 据 in this explicit self-attribution is part of 根据, not a report cue.
    # Continue searching the remainder for quotes or a separate report.
    self_basis = "根据我的要求"
    evidence = text[len(self_basis):] if text.startswith(self_basis) else text
    match = re.search(QUOTE_OR_REPORT, evidence)
    return match[0] if match else None


def external_attribution(text: str) -> re.Match | None:
    return _EXTERNAL_PARTY.search(text)


def documentary_header(text, *, observational=False):
    """Locate the record noun inside a closed attribution header."""
    match = _DOCUMENT_BASIS.fullmatch(text) or _DOCUMENT_INSPECTION.fullmatch(text)
    if match is None:
        return None
    group = match.lastgroup
    document = match[group]
    if observational and (_AMBIGUOUS_DOCUMENT.search(document) or _NONOBSERVATIONAL_DOCUMENT.search(document)):
        return None
    return match.span(group)


def source_anchor(source, start, raw_sha256):
    """Bind a displayed span to exact UTF-8 source and Unicode scalar coordinates."""
    end = start + len(source)
    identifier = sha256(f"{raw_sha256}:{start}:{end}".encode()).hexdigest()[:24]
    return {"id": identifier, "source": source, "span": {"start": start, "end": end}}


def question_boundary(text, end):
    return re.match(r"\s*[。！？!?；;.]*[？?]", text[end:]) is not None


def reported_complement_spans(turn):
    return tuple((edge["target"]["span"]["start"], edge["target"]["span"]["end"])
                 for edge in turn.get("relations", ()) if edge.get("scope") in {"REPORTED_COMPLEMENT", "DOCUMENTARY_BASIS"})


def fingerprint(item):
    result = {key: item[key] for key in CLAIM_KEYS}
    if item.get("operator") is not None:
        result["operator"] = item["operator"]
    return result


def occurrence(source, start, *, field, subject, hard, operator=None, condition=None, reason=None,
               matches=(), reference=None, repair=None):
    end = start + len(source)
    identifier = sha256(f"{start}:{end}:{field}:{source}".encode()).hexdigest()[:24]
    return {
        "id": identifier, "kind": "obligation" if hard else "unresolved_field", "field": field,
        "source": source, "span": {"start": start, "end": end}, "subject": subject,
        "condition": condition, "operator": operator, "hard": hard, "reference": reference,
        "status": "UNKNOWN" if reason and reason != "AWAITING_CONFIRMATION" else "PROVISIONAL",
        "reason": reason or "AWAITING_CONFIRMATION",
        "matches": [fingerprint(item) for item in matches], "repair": repair,
    }


def _covered_fingerprints(claims):
    by_id = {item["id"]: item for item in claims if item.get("id")}
    superseded = set()
    covered = {}
    weekly_corrections = {}

    from .decision_cognition import METRICS

    def add(item, *, historical=False, corrected_in=None, repeated_proposal=False):
        start = item.get("source_revision") if historical else None
        end = (item.get("withdrawn_revision") or start) if historical else None
        field = item["field"]
        if corrected_in and start and (repeated_proposal or field.rpartition("_")[0] in METRICS
                                      or field in {"hours_min", "hours_max"}):
            # Identical restatements deduplicate to this ledger entry. Exact
            # occurrences before the accepted edit remain linked to its history.
            end = max(end, corrected_in - 1)
        key = tuple(item[field] for field in CLAIM_KEYS)
        covered.setdefault(key, set()).add((start, end, item.get("operator")))

    for item in claims:
        replaces = item.get("replaces_proposal")
        if replaces in by_id and item.get("confirmed_at") and by_id[replaces]["status"] == "OBSOLETE":
            add(by_id[replaces], historical=True, corrected_in=item.get("proposal_replacement_revision"), repeated_proposal=True)
        withdrawn = item["status"] == "WITHDRAWN" and item.get("source_revision") is not None
        if item["status"] not in CONFIRMED and not withdrawn:
            continue
        add(item, historical=withdrawn)
        descendant = item
        prior = item.get("supersedes")
        while prior in by_id and prior not in superseded and by_id[prior]["status"] == "SUPERSEDED":
            superseded.add(prior)
            predecessor = by_id[prior]
            corrected_in = descendant.get("source_revision")
            add(predecessor, historical=True, corrected_in=corrected_in)
            if corrected_in and predecessor["field"] in {"hours_min", "hours_max"}:
                weekly_corrections.setdefault(corrected_in, []).append((fingerprint(predecessor), fingerprint(descendant)))
            descendant = predecessor
            prior = predecessor.get("supersedes")
    return covered, weekly_corrections


def _repair_key(claim, operator, source):
    # A restatement can qualify the original expression. Sharing only a field
    # and amount would incorrectly equate distinct expenses and obligations.
    units = rf"(?:{CNY}|{MONTH})" if claim["field"] == "rent_parking_max" else CNY
    expression = re.sub(units, "", normalize("NFC", source), flags=re.IGNORECASE)
    expression = re.sub(r"\s+", "", expression)
    return (claim["field"], claim["subject"], claim["value"], operator, expression)


def blocking_obligations(semantic_turns, claims, options, *, scoped_spans=None):
    """Keep raw obligations current through explicit confirmation and revision links."""
    covered, weekly_corrections = _covered_fingerprints(claims)
    qualified = set()
    observed_replacements = {}
    attributed_consequences = {}
    for semantic in semantic_turns:
        if attribution := semantic.get("consequence_attribution"):
            original = attribution["previous"]
            identity = original["revision"], original["raw_sha256"]
            attributed_consequences.setdefault(identity, []).append(original["anchor"]["span"])
    for claim in claims:
        metadata = claim.get("metadata") or {}
        binding = metadata.get("numeric_qualification")
        if (binding and claim["status"] in CONFIRMED | {"SUPERSEDED", "WITHDRAWN"}
                and binding["qualification"]["revision"] == claim.get("source_revision")):
            original = binding["original"]
            qualified.add((original["revision"], original["raw_sha256"], binding["prior_obligation_id"],
                           original["anchor"]["id"]))
        source = metadata.get("observation_source")
        if source and claim.get("replaces_proposal") and claim.get("confirmed_at"):
            raw_identity = source["revision"], source["raw_sha256"]
            observed_replacements.setdefault(raw_identity, []).append(source["anchor"]["span"])
    confirmed_options = {option["label"] for option in options if option["status"] == "CONFIRMED"}
    groups = []
    subsequent = set()
    for semantic in reversed(semantic_turns):
        raw = semantic.get("raw_turn", {})
        turn = raw.get("revision")
        spans = scoped_spans.get(turn, ()) if scoped_spans else ()
        identity = turn, raw.get("raw_sha256")
        spans = (*spans, *observed_replacements.get(identity, ()), *attributed_consequences.get(identity, ()))
        obligations = semantic["obligations"]
        for prior, replacement in weekly_corrections.get(turn, ()):
            targets = [item for item in obligations if item["source"] == replacement["source"]
                       and item["status"] != "UNKNOWN" and replacement in item["matches"]
                       and item["hard"] and not item["condition"] and not item["reference"]]
            if len(targets) == 1:
                cutoff = targets[0]["span"]["start"]
                preceding = [item["span"] for item in obligations if item["source"] == prior["source"]
                             and item["hard"] and item["status"] != "UNKNOWN" and not item["condition"]
                             and not item["reference"] and item["matches"] == [prior] and item["span"]["end"] <= cutoff]
                spans = (*spans, *preceding)
        repaired_here = set()
        unresolved = []
        for obligation in obligations:
            if not obligation["hard"]:
                continue
            if any(span["start"] <= obligation["span"]["start"]
                   and obligation["span"]["end"] <= span["end"] for span in spans):
                continue
            repair = obligation.get("repair")
            source = obligation["source"]
            if repair and qualified and raw.get("raw_sha256"):
                digest = raw["raw_sha256"]
                anchor = source_anchor(source, obligation["span"]["start"], digest)
                if (turn, digest, obligation["id"], anchor["id"]) in qualified:
                    continue
            if repair and _repair_key(repair, repair["operator"], source) in subsequent:
                continue
            if obligation["status"] != "UNKNOWN":
                matching = []
                for item in obligation["matches"]:
                    key = tuple(item[field] for field in CLAIM_KEYS)
                    operator = item.get("operator")
                    if any((start is None or turn is not None and start <= turn <= end)
                           and (operator is None or saved_operator is None or operator == saved_operator)
                           for start, end, saved_operator in covered.get(key, ())):
                        matching.append(item)
                if matching:
                    if obligation["operator"] and not obligation["condition"]:
                        repaired_here.update(_repair_key(item, obligation["operator"], source) for item in matching
                                             if not item["subject"] or item["subject"] in confirmed_options)
                    continue
            unresolved.append(obligation)
        subsequent.update(repaired_here)
        groups.append(unresolved)
    return [item for turn in reversed(groups) for item in turn]
