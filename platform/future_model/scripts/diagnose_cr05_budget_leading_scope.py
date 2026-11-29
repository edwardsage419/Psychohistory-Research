"""Compare interior budget protection with and without inherited clause scope."""
from dataclasses import dataclass
from functools import partial
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from unittest.mock import patch

from psychohistory import decision_language as language

from diagnose_cr04_revisions import DIGEST, ROOT, create_conversation_root
from diagnose_cr05_budget_clause_scope import CONTROLS, TRANSFER
from diagnose_cr05_budget_quote_scope import NEW_CONTROLS
from diagnose_cr05_reported_budget_alternatives import CASES, CONTINUATION_BASE, CONTINUATION_CASES, trace


ALT = "预算500元以内，或者提供接送"
RESET = "但我要求预算600元以内"
INVOICE = "必须取得纸质发票"
CONTRACT = "必须签书面合同"
REFUND = "必须核实退款"
GUARD = "如果场地远"
REPORT = "中介说必须签书面合同"
ORIGINAL_SPANS = language._budget_sentence_spans
REPORT_PREFIX = re.compile(
    r"(?P<actor>[\u4e00-\u9fff]{1,8}?)\s*(?:说|称|表示)\s*[:：]?\s*"
    r"(?=如果|假如|若|要是|必须|务必)"
)


@dataclass(frozen=True)
class Probe:
    name: str
    text: str
    confirmed_bound: str | None = None
    alternative: str | None = None
    prior: tuple[str, ...] = ()
    condition: str | None = None
    actor: str | None = None


PROBES = (
    Probe("invoice", f"{INVOICE}，{ALT}", alternative=ALT, prior=(INVOICE,)),
    Probe("two_requirements", f"{CONTRACT}，{REFUND}，{ALT}", alternative=ALT, prior=(CONTRACT, REFUND)),
    Probe("invoice_real_budget", f"{INVOICE}，预算500元以内", "500", prior=(INVOICE,)),
    Probe("invoice_independent_or", f"{INVOICE}，预算500元以内，方案甲可自驾或者乘地铁", "500", prior=(INVOICE,)),
    Probe("invoice_reset", f"{INVOICE}，{ALT}，{RESET}", "600", ALT, (INVOICE,)),
    Probe("invoice_quoted_branch", f'{INVOICE}，预算500元以内，或者承诺“接送，报销车费”',
          alternative='预算500元以内，或者承诺“接送，报销车费”', prior=(INVOICE,)),
    Probe("prior_numeric_bound", f"必须保留200元余量，{ALT}", alternative=ALT, prior=("必须保留200元余量",)),
    Probe("guarded_prior", f"{GUARD}，{REFUND}，{ALT}", alternative=ALT, prior=(REFUND,), condition=GUARD),
    Probe("guarded_reset", f"{GUARD}，{REFUND}，{ALT}，{RESET}", alternative=f"{ALT}，{RESET}",
          prior=(REFUND,), condition=GUARD),
    Probe("guarded_real_budget", f"{GUARD}，{REFUND}，预算500元以内", prior=(REFUND,), condition=GUARD),
    Probe("reported_prior", f"{REPORT}，{ALT}", alternative=ALT, prior=(REPORT,), actor="中介"),
    Probe("reported_reset", f"{REPORT}，{ALT}，{RESET}", "600", ALT, (REPORT,), actor="中介"),
    Probe("reported_real_budget", f"{REPORT}，预算500元以内", prior=(REPORT,), actor="中介"),
    Probe("reported_and_guarded_reset", f"中介说{GUARD}，{REFUND}，{ALT}，{RESET}", alternative=f"{ALT}，{RESET}",
          prior=(REFUND,), condition=f"中介说{GUARD}", actor="中介"),
    Probe("unclassified_report", f"小林说必须签书面合同，{ALT}", alternative=ALT,
          prior=("小林说必须签书面合同",), actor="小林"),
    Probe("prior_option", f"方案甲要求签书面合同，{ALT}", alternative=ALT),
    Probe("unclassified_reported_guard", f"小林说{GUARD}，{REFUND}，{ALT}，{RESET}", alternative=f"{ALT}，{RESET}",
          prior=(REFUND,), condition=f"小林说{GUARD}", actor="小林"),
    Probe("description_before_budget", f"合同说明必须核实退款，{ALT}", alternative=ALT,
          prior=("合同说明必须核实退款",)),
    Probe("explicit_owner_reset_before_budget", f"{REPORT}，但我{REFUND}，{ALT}，{RESET}", "600", ALT,
          prior=(REPORT, f"但我{REFUND}")),
)


@dataclass(frozen=True)
class ScopedMatch:
    match: object
    guard: dict | None = None
    actor: dict | None = None
    source_offset: int = 0

    def group(self, *names):
        scoped = {"actor": self.actor, "condition": self.guard}
        return tuple(scoped[name]["source"] if scoped[name] else self.match[name] for name in names)

    def start(self, name):
        if name == "actor" and self.actor:
            return self.actor["span"]["start"] - self.source_offset
        return self.match.start(name)


def incoming_scope(sentence, offset):
    # Read the original host's relations while keeping its original segmentation in this diagnostic pass.
    with patch.object(language, "_budget_sentence_spans", ORIGINAL_SPANS):
        semantic = language.interpret(sentence, compose=True)["semantic"]
    guard = actor = None
    for relation in semantic["relations"]:
        if relation.get("target", {}).get("span", {}).get("start") != offset:
            continue
        if relation["kind"] == "condition":
            guard = relation["guard"]
        elif relation["kind"] == "attribution":
            actor = relation["actor"]
    return guard, actor


def reported_scope(prefix):
    guard = actor = None
    for clause, offset in language._parts(prefix, ",，"):
        if language._REPORT_RESET.match(clause):
            guard = actor = None
        if language._GUARD_OPENERS.match(clause):
            continue
        if report := REPORT_PREFIX.match(clause):
            actor = {"source": report["actor"], "span": {"start": offset + report.start("actor")}}
            guard = {"source": clause} if language._GUARD_OPENERS.match(clause[report.end():]) else None
    return guard, actor


def leading_spans(text, *, retain_scope, recognize_reports=False):
    for sentence, start, recognized in ORIGINAL_SPANS(text):
        if recognized is not None or "预算" not in sentence:
            yield sentence, start, recognized
            continue
        for clause, offset in language._parts(sentence, ",，"):
            if not offset or "预算" not in clause:
                continue
            suffix = sentence[offset:]
            if not (detected := language._budget_alternative(suffix)):
                continue
            match, continuation = detected
            guard, actor = incoming_scope(sentence, offset) if retain_scope else (None, None)
            prefix = sentence[:offset].rstrip()[:-1].rstrip()
            if recognize_reports:
                report_guard, report_actor = reported_scope(prefix)
                guard, actor = guard or report_guard, actor or report_actor
            tail = suffix[continuation:]
            reset = language._INDEPENDENT_BUDGET.fullmatch(tail)
            yield prefix, start, None
            scoped_match = ScopedMatch(match, guard, actor, offset)
            if not guard and reset and (not reset["bound"] or language.comparison(reset["bound"]) in {"<", "<="}):
                yield suffix[:continuation].rstrip()[:-1].rstrip(), start + offset, scoped_match
                yield tail, start + offset + continuation, None
            else:
                yield suffix, start + offset, scoped_match
            break
        else:
            yield sentence, start, None


def replay(cases):
    with TemporaryDirectory() as root:
        hub = create_conversation_root(Path(root), candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)
        return {name: trace(hub, text, base=CONTINUATION_BASE, include_spans=True, include_context=True)
                for name, text in cases}


def metrics(rows):
    results = {key: [] for key in ("unexpected_amount", "missing_bound", "missing_alternative", "missing_prior",
                                    "lost_context", "invalid_spans")}
    for probe in PROBES:
        row = rows[probe.name]
        expected = [["cost_max", probe.confirmed_bound]] if probe.confirmed_bound else []
        actual = [claim for claim in row["confirmed_added"] if claim[0] in {"cost", "cost_max"}]
        if any(claim not in expected for claim in actual):
            results["unexpected_amount"].append(probe.name)
        if any(claim not in actual for claim in expected):
            results["missing_bound"].append(probe.name)
        obligations = row["obligation_context"]
        if any(not any(source == prior for source, _, _, _ in obligations) for prior in probe.prior):
            results["missing_prior"].append(probe.name)
        if probe.alternative:
            alternatives = [item for item in obligations if item[0] == probe.alternative and
                            item[1] in {"VERIFY_EXPRESSION", "VERIFY_CONDITION", "VERIFY_SUBJECT"}]
            if not alternatives:
                results["missing_alternative"].append(probe.name)
            if (alternatives or probe.condition or probe.actor) and not any(
                    item[2:] == [probe.condition, probe.actor] for item in alternatives):
                results["lost_context"].append(probe.name)
        if any(row["text"][span["start"]:span["end"]] != item[0] for item, span in
               zip(obligations, row["obligation_spans"], strict=True)):
            results["invalid_spans"].append(probe.name)
    return results


def main():
    probes = [(probe.name, probe.text + "。") for probe in PROBES]
    historical = [(f"prior/{case.name}", case.text + "。") for case in (*CONTROLS, *TRANSFER, *NEW_CONTROLS)]
    historical += [(f"original/{name}", text) for name, text in CASES]
    historical += [(f"continuation/{name}", text) for name, text in CONTINUATION_CASES]
    cases = probes + historical
    arms = {"installed": replay(cases)}
    for name, retain_scope, recognize_reports in (
        ("split", False, False), ("retain_scope", True, False), ("retain_reported_guards", True, True),
    ):
        with patch.object(language, "_budget_sentence_spans", partial(leading_spans, retain_scope=retain_scope,
                                                                     recognize_reports=recognize_reports)):
            arms[name] = replay(cases)
    summary = {name: {**metrics(rows), "changed_historical": [key for key, _ in historical
                                                              if rows[key] != arms["installed"][key]]}
               for name, rows in arms.items()}
    print(json.dumps({"metrics": summary, "outcomes": arms}, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
