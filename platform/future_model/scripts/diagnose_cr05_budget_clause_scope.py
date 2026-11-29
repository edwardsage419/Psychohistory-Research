"""Compare whole-sentence and clause-level budget guards on authored controls."""
from contextlib import ExitStack
from dataclasses import dataclass
import json
from pathlib import Path
import re
from subprocess import check_output
from tempfile import TemporaryDirectory
from types import ModuleType
from unittest.mock import patch

from psychohistory import decision_conversation, decision_conversation_math, decision_language
from psychohistory.decision_semantics import CNY, COMPARATORS, comparison

from diagnose_cr04_revisions import DIGEST, ROOT, create_conversation_root
from diagnose_cr05_reported_budget_alternatives import CASES, CONTINUATION_BASE, CONTINUATION_CASES, trace


@dataclass(frozen=True)
class Case:
    name: str
    text: str
    allowed_bound: str | None
    obligation_source: str | None = None


ALTERNATIVE = "预算500元以内，或者提供接送"
RESET = "但我要求预算600元以内"
CONTROLS = (
    Case("two_branches", ALTERNATIVE, None, ALTERNATIVE),
    Case("three_branches", ALTERNATIVE + "，或者报销车费", None, ALTERNATIVE + "，或者报销车费"),
    Case("general_continuation", ALTERNATIVE + "，然后比较两家", None, ALTERNATIVE + "，然后比较两家"),
    Case("unmarked_alternative_cap", ALTERNATIVE + "，预算600元以内也行", None, ALTERNATIVE + "，预算600元以内也行"),
    Case("unmarked_cap", ALTERNATIVE + "，预算600元以内", None, ALTERNATIVE + "，预算600元以内"),
    Case("explicit_reset", ALTERNATIVE + "，" + RESET, "600", ALTERNATIVE),
    Case("explicit_reset_after_three", ALTERNATIVE + "，或者报销车费，" + RESET, "600", ALTERNATIVE + "，或者报销车费"),
    Case("reported_reset", "小林说" + ALTERNATIVE + "，" + RESET, "600", "小林说" + ALTERNATIVE),
    Case("reset_condition", ALTERNATIVE + "，" + RESET + "，前提是可以退款", None, ALTERNATIVE + "，" + RESET + "，前提是可以退款"),
    Case("reset_inside_branch", ALTERNATIVE + "，" + RESET + "才考虑", None, ALTERNATIVE + "，" + RESET + "才考虑"),
    Case("preposed_ceiling", "预算不超过500元，或者提供接送", None, "预算不超过500元，或者提供接送"),
    Case("preposed_maximum", "我要求预算最多500元或者提供接送", None, "我要求预算最多500元或者提供接送"),
    Case("preposed_attribute", "小林称预算低于500元，或者提供接送", None, "小林称预算低于500元，或者提供接送"),
    Case("preposed_guard", "如果场地远，预算≤500元，或者提供接送", None, "如果场地远，预算≤500元，或者提供接送"),
    Case("preposed_grouped", "我要求预算不超过1,500元，或者提供接送", None, "我要求预算不超过1,500元，或者提供接送"),
    Case("independent_ceiling", "预算不超过500元，方案甲可自驾或者乘地铁", "500"),
    Case("standalone_ceiling", "预算不超过500元", "500"),
    Case("standalone_conjunction", "预算不超过500元，而且必须提供接送", "500"),
    Case("standalone_epistemic", "预算不超过500元，或许可以坐地铁", "500"),
)
TRANSFER = (
    Case("quoted_branch_with_comma", '预算500元以内，或者承诺“提供接送，报销车费”', None,
         '预算500元以内，或者承诺“提供接送，报销车费”'),
    Case("quoted_independent_note", '预算500元以内，方案甲备注写着“或者接送”', "500"),
    Case("initial_contract_requirement", "必须签书面合同，" + ALTERNATIVE, None, ALTERNATIVE),
    Case("total_budget", "总预算不超过500元，或者提供接送", None, "总预算不超过500元，或者提供接送"),
    Case("paired_disjunction", "要么预算500元以内，要么提供接送", None, "要么预算500元以内，要么提供接送"),
    Case("reported_reset_condition", "小林说" + ALTERNATIVE + "，" + RESET + "，前提是可以退款", None,
         "小林说" + ALTERNATIVE + "，" + RESET + "，前提是可以退款"),
    Case("reported_preposed_reset", "小林说" + ALTERNATIVE + "，但我要求预算不超过600元", "600",
         "小林说" + ALTERNATIVE),
)

FROZEN_HOST = "0f4facdf1f5a86e9d9412cfeb0142f76bcbac6d2"


def load_frozen_language(revision):
    module = ModuleType(f"psychohistory._cr05_language_{revision[:8]}")
    module.__file__ = decision_language.__file__
    module.__package__ = decision_language.__package__
    source = check_output([
        "git", "show", f"{revision}:platform/future_model/src/psychohistory/decision_language.py",
    ], cwd=ROOT)
    exec(compile(source, module.__file__, "exec"), vars(module))
    return module


language = load_frozen_language(FROZEN_HOST)
CURRENT_ALTERNATIVE = language._BUDGET_ALTERNATIVE
CURRENT_SPANS = language._budget_sentence_spans
PREPOSED_ALTERNATIVE = re.compile(
    r"(?:(?P<actor>[\u4e00-\u9fff]{1,8}?)\s*(?:说|称|表示)\s*[:：]?\s*)?"
    rf"(?:{language._PERSONAL_BUDGET_REQUIREMENT})?"
    rf"(?:(?P<condition>(?:如果|假如|若|要是)[^，,]{{1,32}})[,，]\s*(?:{language._PERSONAL_BUDGET_REQUIREMENT})?)?"
    rf"{language._BUDGET_PERIOD}预算\s*(?P<bound>{COMPARATORS.pattern})\s*{language._COUNT}\s*(?:{CNY})?\s*"
    rf"{language._BUDGET_OR}{language._BUDGET_CLAUSE_CHAR}+"
)
OR_CLAUSE = re.compile(r"(?:或者|或(?!者|许|然))\s*\S")
INDEPENDENT_RESET = re.compile(
    rf"(?:但(?:是)?|而|不过)\s*{language._PERSONAL_BUDGET_REQUIREMENT}"
    rf"{language._BUDGET_PERIOD}预算\s*(?:{language._COUNT}\s*(?:{CNY})\s*(?:以内|以下)"
    rf"|(?P<bound>{COMPARATORS.pattern})\s*{language._COUNT}\s*(?:{CNY}))"
)


def first_alternative(sentence):
    """Find the first complete head and its contiguous alternative branches."""
    clauses = list(language._parts(sentence, ",，"))
    # A budget and its first alternative take at most three clauses with a guard.
    for index, (clause, start) in enumerate(clauses[:3]):
        end = start + len(clause)
        head = sentence[:end]
        match = CURRENT_ALTERNATIVE.fullmatch(head)
        if not match:
            preposed = PREPOSED_ALTERNATIVE.fullmatch(head)
            if preposed and comparison(preposed["bound"]) in {"<", "<="}:
                match = preposed
        if match:
            for branch, offset in clauses[index + 1:]:
                if not OR_CLAUSE.match(branch):
                    return match, offset
            return match, len(sentence)
    return None


class WholeRemainderGuard:
    """Adapt a detected prefix to the host's existing whole-span obligation."""

    @staticmethod
    def fullmatch(sentence):
        if match := CURRENT_ALTERNATIVE.fullmatch(sentence):
            return match
        found = first_alternative(sentence)
        return found[0] if found else None


def independent_reset(tail):
    reset = INDEPENDENT_RESET.fullmatch(tail)
    return reset and (not reset["bound"] or comparison(reset["bound"]) in {"<", "<="})


def clause_spans(text, *, explicit_only, use_current_spans=True):
    spans = CURRENT_SPANS(text) if use_current_spans else language._parts(text, language._SENTENCE_ENDS)
    for sentence, start in spans:
        if not CURRENT_ALTERNATIVE.fullmatch(sentence) and (found := first_alternative(sentence)):
            _, offset = found
            tail = sentence[offset:]
            if tail and (not explicit_only or independent_reset(tail)):
                head = sentence[:offset].rstrip()[:-1].rstrip()
                yield head, start
                yield tail, start + offset
                continue
        yield sentence, start


def replay(cases, *, interpreter=language.interpret, include_context=False):
    with ExitStack() as contexts:
        if interpreter is not None:
            contexts.enter_context(patch.object(decision_conversation, "interpret", interpreter))
            contexts.enter_context(patch.object(decision_conversation_math, "interpret", interpreter))
        root = contexts.enter_context(TemporaryDirectory())
        hub = create_conversation_root(Path(root), candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)
        if interpreter is not None:
            hub._parse = interpreter
        return {name: trace(hub, text, base=CONTINUATION_BASE, include_spans=True, include_context=include_context)
                for name, text in cases}


def score(rows, cases):
    result = {"unexpected_amounts": [], "missing_independent_bounds": [], "missing_exact_scope": [], "invalid_spans": []}
    for case in cases:
        row = rows[case.name]
        expected = [["cost_max", case.allowed_bound]] if case.allowed_bound else []
        actual = [claim for claim in row["confirmed_added"] if claim[0] in {"cost", "cost_max"}]
        if any(claim not in expected for claim in actual):
            result["unexpected_amounts"].append(case.name)
        if any(claim not in actual for claim in expected):
            result["missing_independent_bounds"].append(case.name)
        if case.obligation_source and not any(
            source == case.obligation_source and reason in {"VERIFY_EXPRESSION", "VERIFY_CONDITION", "VERIFY_SUBJECT"}
            for source, reason in row["obligations"]
        ):
            result["missing_exact_scope"].append(case.name)
        for (source, _), span in zip(row["obligations"], row["obligation_spans"], strict=True):
            if row["text"][span["start"]:span["end"]] != source:
                result["invalid_spans"].append(case.name)
    return result


def main():
    controls = [(case.name, case.text + "。") for case in (*CONTROLS, *TRANSFER)]
    historical = [(f"original/{name}", text) for name, text in CASES] + [
        (f"continuation/{name}", text) for name, text in CONTINUATION_CASES
    ]
    cases = controls + historical
    outcomes = {"current": replay(cases)}
    with patch.object(language, "_BUDGET_ALTERNATIVE", WholeRemainderGuard()):
        outcomes["whole_remainder"] = replay(cases)
        for name, explicit_only in (("last_branch", False), ("explicit_reset", True)):
            with patch.object(language, "_budget_sentence_spans",
                              lambda text: clause_spans(text, explicit_only=explicit_only)):
                outcomes[name] = replay(cases)
        with patch.object(language, "_budget_sentence_spans",
                          lambda text: clause_spans(text, explicit_only=True, use_current_spans=False)):
            outcomes["checked_reset"] = replay(cases)
    metrics = {}
    for name, rows in outcomes.items():
        metrics[name] = {
            "controls": score(rows, CONTROLS),
            "transfer": score(rows, TRANSFER),
            "changed_historical": [key for key, _ in historical if rows[key] != outcomes["current"][key]],
        }
    print(json.dumps({"metrics": metrics, "outcomes": outcomes}, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
