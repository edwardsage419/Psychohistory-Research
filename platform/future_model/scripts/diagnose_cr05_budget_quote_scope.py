"""Replay a quote-aware budget scope candidate without changing the installed host."""
import argparse
from functools import partial
import json
import re
from unittest.mock import patch

from psychohistory.decision_semantics import CNY, COMPARATORS, comparison

from diagnose_cr05_budget_clause_scope import (
    CONTROLS, CURRENT_ALTERNATIVE, TRANSFER, Case, WholeRemainderGuard, clause_spans,
    first_alternative, independent_reset, language, replay, score,
)
from diagnose_cr05_reported_budget_alternatives import CASES, CONTINUATION_CASES


NUMERIC_BUDGET_HEAD = re.compile(
    r"(?:(?P<actor>[\u4e00-\u9fff]{1,8}?)\s*(?:说|称|表示)\s*[:：]?\s*)?"
    rf"(?:{language._PERSONAL_BUDGET_REQUIREMENT})?"
    rf"(?:(?P<condition>(?:如果|假如|若|要是)[^，,]{{1,32}})[,，]\s*(?:{language._PERSONAL_BUDGET_REQUIREMENT})?)?"
    rf"(?P<paired>要么\s*)?{language._BUDGET_PERIOD}(?:总)?预算\s*"
    rf"(?:(?P<bound>{COMPARATORS.pattern})\s*(?:(?:为|是)\s*)?{language._COUNT}\s*(?:{CNY})?\s*(?:以内|以下)?"
    rf"|{language._COUNT}\s*(?:{CNY})?\s*(?:以内|以下))"
)
OR = re.compile(r"(?:或者|或(?!者|许|然))\s*\S")
PAIRED_OR = re.compile(r"(?:、\s*)?要么\s*\S")
CONTRACT_REQUIREMENT = re.compile(r"(?:(?:我|本人)\s*)?(?:必须|务必)\s*签(?:订|署)?书面合同")

NEW_CONTROLS = (
    Case("quoted_branch_with_period", '预算500元以内，或者承诺“提供接送。也能报销车费。”', None,
         '预算500元以内，或者承诺“提供接送。也能报销车费。”'),
    Case("inline_quoted_branch", '我要求总预算不超过500元或者承诺「提供接送，报销车费」', None,
         '我要求总预算不超过500元或者承诺「提供接送，报销车费」'),
    Case("reported_quoted_branch", '小林说预算500元以内，或者承诺“提供接送，报销车费”', None,
         '小林说预算500元以内，或者承诺“提供接送，报销车费”'),
    Case("standalone_total_bound", "我要求总预算不超过500元", "500"),
    Case("paired_with_reset", "要么总预算500元以内，要么提供接送，但我要求预算600元以内", "600",
         "要么总预算500元以内，要么提供接送"),
    Case("contract_and_total_disjunction", "我务必签署书面合同，总预算500元以内，或者提供接送", None,
         "总预算500元以内，或者提供接送"),
    Case("contract_then_standalone_bound", "必须签书面合同，预算不超过500元", "500"),
    Case("contract_then_quote_note", '必须签书面合同，预算500元以内，方案甲备注写着“或者接送”', "500"),
    Case("contract_guard", "如果必须签书面合同，预算500元以内，或者提供接送", None,
         "如果必须签书面合同，预算500元以内，或者提供接送"),
    Case("contract_outside_quote", '必须签书面合同，预算500元以内，或者采用“提供接送，报销车费”方案', None,
         '预算500元以内，或者采用“提供接送，报销车费”方案'),
    Case("quoted_marker_only", '预算不超过500元，方案甲的备注是“要么报销，要么接送”', "500"),
    Case("paired_separator", "要么预算500元以内、要么提供接送", None, "要么预算500元以内、要么提供接送"),
    Case("ceiling_copula", "总预算上限为500元，或者提供接送", None, "总预算上限为500元，或者提供接送"),
    Case("preposed_and_postposed_ceiling", '预算最多500元以内，或者采用“接送，报销”方案', None,
         '预算最多500元以内，或者采用“接送，报销”方案'),
    Case("standalone_copula", "总预算上限为500元", "500"),
    Case("standalone_comparison_or", "预算低于或等于500元", "500"),
)
LEADING_BOUNDARIES = (
    Case("leading_invoice", "必须取得纸质发票，预算500元以内，或者提供接送", None,
         "预算500元以内，或者提供接送"),
    Case("two_leading_requirements", "必须签书面合同，必须核实退款，预算500元以内，或者提供接送", None,
         "预算500元以内，或者提供接送"),
)
INDEPENDENT_CONTRACT = {
    "initial_contract_requirement": "必须签书面合同",
    "contract_and_total_disjunction": "我务必签署书面合同",
    "contract_then_standalone_bound": "必须签书面合同",
    "contract_then_quote_note": "必须签书面合同",
    "contract_outside_quote": "必须签书面合同",
}


def numeric_alternative(sentence):
    clauses = list(language._parts(sentence, ",，"))
    # The left branch takes one clause and can have one preceding guard.
    for index, (clause, start) in enumerate(clauses[:2]):
        text = sentence[:start + len(clause)]
        head = NUMERIC_BUDGET_HEAD.match(text)
        if not head or head["bound"] and comparison(head["bound"]) not in {"<", "<="}:
            continue
        marker = PAIRED_OR if head["paired"] else OR
        inline = text[head.end():].strip()
        branch_index = index if inline else index + 1
        if branch_index >= len(clauses):
            continue
        if not marker.match(inline or clauses[branch_index][0]):
            continue
        for clause, offset in clauses[branch_index + 1:]:
            if not marker.match(clause):
                return head, offset
        return head, len(sentence)
    return None


def alternative(sentence):
    return first_alternative(sentence) or numeric_alternative(sentence)


class QuoteAwareGuard:
    @staticmethod
    def fullmatch(sentence):
        if match := CURRENT_ALTERNATIVE.fullmatch(sentence):
            return match
        detected = alternative(sentence)
        return detected[0] if detected else None


def quote_aware_spans(text):
    for sentence, start in language._parts(text, language._SENTENCE_ENDS):
        clauses = list(language._parts(sentence, ",，"))
        if len(clauses) > 1 and CONTRACT_REQUIREMENT.fullmatch(clauses[0][0]):
            _, offset = clauses[1]
            if alternative(sentence[offset:]):
                yield clauses[0][0], start
                sentence, start = sentence[offset:], start + offset
        if not CURRENT_ALTERNATIVE.fullmatch(sentence) and (detected := alternative(sentence)):
            _, offset = detected
            tail = sentence[offset:]
            if tail and independent_reset(tail):
                yield sentence[:offset].rstrip()[:-1].rstrip(), start
                yield tail, start + offset
                continue
        yield sentence, start


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", action="store_true", help="Replay the installed host in place of the shadow guard")
    args = parser.parse_args()
    authored = [(case.name, case.text + "。") for case in (*CONTROLS, *TRANSFER, *NEW_CONTROLS, *LEADING_BOUNDARIES)]
    historical = [(f"original/{name}", text) for name, text in CASES] + [
        (f"continuation/{name}", text) for name, text in CONTINUATION_CASES
    ]
    cases = authored + historical
    with patch.object(language, "_BUDGET_ALTERNATIVE", WholeRemainderGuard()), patch.object(
        language, "_budget_sentence_spans", partial(clause_spans, explicit_only=True, use_current_spans=False)
    ):
        baseline = replay(cases)
    if args.release:
        candidate = replay(cases, interpreter=None)
    else:
        with patch.object(language, "_BUDGET_ALTERNATIVE", QuoteAwareGuard()), patch.object(
            language, "_budget_sentence_spans", quote_aware_spans
        ):
            candidate = replay(cases)

    metrics = {}
    for arm, rows in (("checked_reset", baseline), ("quote_aware", candidate)):
        metrics[arm] = {
            "controls": score(rows, CONTROLS),
            "transfer": score(rows, TRANSFER),
            "new_controls": score(rows, NEW_CONTROLS),
            "leading_boundaries": score(rows, LEADING_BOUNDARIES),
            "missing_contract": [name for name, source in INDEPENDENT_CONTRACT.items() if
                                 [source, "VERIFY_BOUND"] not in rows[name]["obligations"]],
            "changed_historical": [name for name, _ in historical if rows[name] != baseline[name]],
        }
    print(json.dumps({"metrics": metrics, "baseline": baseline, "candidate": candidate}, ensure_ascii=False,
                     sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
