"""Bounded, source-grounded what-if queries. Results carry no action authority."""

from dataclasses import dataclass, replace
from decimal import Decimal
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from typing import NamedTuple
import re

from .contracts import canonical
from .decision_feasibility import METHOD, check_constraint
from .decision_joint_schedule import ScheduleMode, ScheduleProblem, ScheduleSearchLimit, ScheduleTask, solve_joint_schedule
from .decision_language import _qualified_number
from .decision_parser_registry import ParserRegistry, RawTurn
from .decision_schedule_language import compile_schedule
from .decision_state import Constraint, Quantity

VERSION = "1.0.0"
MAX_WORLDS = 32
MAX_CLAUSES = 32
MAX_QUERY_TURNS = 12
MAX_BYTES = 2400
CONFIRM = "只按这些条件试算"
INTRO = re.compile(r"^试算\s*[：:]\s*")
SCHEDULE_INTRO = re.compile(r"^试算\s*[：:]\s*排程\s*[：:]\s*")
PARTS = re.compile(r"[^。；;，,！？!?\n]+")
NAME = r"[\w· -]{1,24}?"
METRIC = r"费用|花费|耗时|用时|工时|收入|到岗|通勤|准确率"
METRICS = {"花费": "费用", "用时": "耗时"}
UNITS = {
    "人民币": ("CNY", Decimal(1)), "人民币元": ("CNY", Decimal(1)),
    "美元": ("USD", Decimal(1)), "欧元": ("EUR", Decimal(1)),
    "小时": ("minute", Decimal(60)), "分钟": ("minute", Decimal(1)),
    "天": ("day", Decimal(1)), "%": ("ratio", Decimal(".01")), "％": ("ratio", Decimal(".01")),
}
NUM = r"(?:[0-9０-９]{1,9}(?:[.．][0-9０-９]{1,2})?|[零〇一二两兩三四五六七八九十百千万萬]{1,12})"
INTERVAL = r"到|至|~|～"
AMOUNT = rf"(?P<low>{NUM})(?:(?:{INTERVAL})(?P<high>{NUM}))?\s*(?P<unit>人民币元|人民币|美元|欧元|小时|分钟|天|[%％])"
MONEY_PREFIX = re.compile(rf"人民币\s*({NUM}(?:(?:{INTERVAL}){NUM})?)\s*元")
PERIOD = r"本周|本月|下周|下月|每周|每月|一次性"
BOUND = re.compile(rf"(?P<metric>{METRIC}|预算|时间)(?P<op>不超过|不能超过|最多|少于|不低于|至少|超过)\s*{AMOUNT}")
VALUE = re.compile(rf"(?:(?P<name>{NAME})(?:的)?)?(?P<metric>{METRIC})(?:是|为|要|需)?\s*{AMOUNT}")
EDIT = re.compile(rf"(?:把|将)?(?P<target>{NAME})(?:的)?(?P<metric>{METRIC})(?P<op>改成|改为|调整到|调到|增加|减少)\s*{AMOUNT}")
ALIAS = re.compile(rf"(?P<name>{NAME})(?:也叫|又叫|简称)(?P<alias>{NAME})")
EXCLUDE = re.compile(rf"(?:不是|不指)(?P<name>{NAME})")
RETRACT = re.compile(r"(?:撤回|取消)(?:刚才|上次)(?:的)?(?:更正|修改)")
QUERY = re.compile(rf"(?P<names>{NAME}(?:(?:和|与|、){NAME})*)(?P<kind>是否可行|能不能做|能否一起做|能一起做吗|能否同时做|哪个更省钱|哪个更省时间|哪一个更便宜)")
OP = {"不超过": "<=", "不能超过": "<=", "最多": "<=", "少于": "<",
      "不低于": ">=", "至少": ">=", "超过": ">"}
KINDS = {"预算": "费用", "时间": "耗时"}
JOINT = {"能否一起做", "能一起做吗", "能否同时做"}
COST = {"哪个更省钱", "哪一个更便宜"}
MONEY = {"CNY", "USD", "EUR"}
FIRST_REF = {"第一个改的", "第一个改"}
LAST_REF = {"刚改的", "刚改", "上次改的", "上次改"}
UNSPECIFIED_REF = {"这个", "那个", "其中一个", "其中一个方案"}
REFS = FIRST_REF | LAST_REF | UNSPECIFIED_REF | {"另一个"}


@dataclass(frozen=True)
class Source:
    raw: RawTurn
    start: int
    end: int

    def __post_init__(self):
        if not 0 <= self.start < self.end <= len(self.raw.text):
            raise ValueError("Invalid query evidence span")

    @property
    def text(self):
        return self.raw.text[self.start:self.end]

    def receipt(self):
        return {**self.raw.describe(), "start": self.start, "end": self.end,
                "excerpt_sha256": sha256(self.text.encode()).hexdigest()}


@dataclass(frozen=True)
class Value:
    low: Decimal
    high: Decimal
    unit: str
    source: Source

    def receipt(self):
        return {"lower": str(self.low), "upper": str(self.high), "unit": self.unit, "source": self.source.receipt()}


@dataclass(frozen=True)
class World:
    values: dict
    lineage: tuple = ()
    score: float | None = None


class ScenarioParent(NamedTuple):
    worlds: tuple[World, ...]
    issue: str | None
    journal: list
    guards: list[Source]
    query: tuple | None
    coverage: list
    aliases: dict[str, set[str]]
    limits: list
    period: str | None
    preferences: list
    branch_id: int

    def joint(self, names, limits, period):
        if (self.issue or self.coverage or not self.worlds or limits != self.limits
                or period != self.period or not all(name in self.aliases for name in names)):
            return "UNKNOWN"
        return _consensus([_evaluate(w, names, limits, period)[0] for w in self.worlds], True)


def _metric(text):
    return METRICS.get(text, KINDS.get(text, text))


def _amount(match, source):
    unit, scale = UNITS[match["unit"]]
    low, high = (_qualified_number(token) for token in (match["low"], match["high"] or match["low"]))
    if low is None or high is None:
        raise ValueError("Unqualified numeral")
    low, high = Decimal(low) * scale, Decimal(high) * scale
    if low > high or high > 10**12:
        raise ValueError("Unsupported interval")
    return Value(low, high, unit, source)


def _valid_unit(metric, unit):
    return unit in {"费用": MONEY, "收入": MONEY, "耗时": {"minute"}, "工时": {"minute"},
                    "通勤": {"minute"}, "到岗": {"day"}, "准确率": {"ratio"}}[metric]


def _scope(raw):
    prefix = INTRO.match(raw.text)
    offset = prefix.end() if prefix else 0
    for match in PARTS.finditer(raw.text, offset):
        left, right = match.span()
        text = match[0]
        if text.strip():
            yield Source(raw, left + len(text) - len(text.lstrip()), right - len(text) + len(text.rstrip()))


def _targets(name, world, aliases):
    names = tuple(aliases)
    if name in UNSPECIFIED_REF:
        return names
    if name in FIRST_REF:
        return world.lineage[:1]
    if name in LAST_REF:
        return world.lineage[-1:]
    if name == "另一个":
        return tuple(item for item in names if world.lineage and item != world.lineage[-1])
    return tuple(item for item in names if name == item or name in aliases[item])


def _query_names(text, aliases):
    # A conjunction inside a registered name may be part of that name.
    # Scan all compatible segmentations instead of splitting it in advance.
    pending, found, visits = [(text, ())], set(), 0
    while pending:
        remaining, group = pending.pop()
        for name, other_names in aliases.items():
            if name in group:
                continue
            for token in (name, *sorted(other_names)):
                visits += 1
                if visits > 2048:
                    return None
                if token == remaining:
                    found.add((*group, name))
                elif remaining.startswith(token) and remaining[len(token):len(token) + 1] in {"和", "与", "、"}:
                    pending.append((remaining[len(token) + 1:], (*group, name)))
    return next(iter(found)) if len(found) == 1 else None


@lru_cache(maxsize=1)
def _model():
    from .decision_sequence_fusion import register_fusion
    from .decision_structured_language import load_candidate

    models = Path(__file__).resolve().parents[2] / "models"
    model = load_candidate(models / "v15_competing_nominal_roles_fusion_zh.json",
                           "f5ec3af2261ee14fbc9e0b9061387f60ec2d0a4e2698e91edea74fd4ef6b0fd7")
    registry = ParserRegistry()
    register_fusion(registry, model)
    return model, registry


def _rank(source, raw_text, match):
    # Scores are diagnostics. The explicit grammar supplies coverage, and the
    # ranking never removes a candidate or authorizes either reading.
    try:
        fusion, registry = _model()
    except (ValueError, OSError):
        return None, {"status": "FROZEN_MODEL_UNAVAILABLE", "authority": "NONE"}
    [batch] = registry.propose(source.raw)
    frames = [frame for frame in batch["candidates"] if source.start <= frame["span"]["start"] < source.end]
    roles = sorted({(frame["kind"], frame.get("reading", "unknown")) for frame in frames})
    diagnostic = {"artifact": fusion.digest, "source": source.receipt(), "status": batch["status"],
                  "roles": roles, "authority": "NONE",
                  "agreement": "REVISION_PROPOSED" if ("revision", "direct") in roles else "NO_DIRECT_REVISION"}
    score = None
    if raw_text == source.text:
        score = next((score for score, _ in fusion.sequence.tag_variants(
            raw_text, ((match.start("low"), match.end("unit")),),
            role_spans=(("reference", *match.span("target")), ("revision_marker", *match.span("op"))), width=1)
        ), None)
    return score, diagnostic


def _apply(worlds, names, metric, op, value):
    updated = []
    missing = False
    for world, candidates in zip(worlds, names, strict=True):
        if not candidates:
            missing = True
        for name in candidates:
            key = name, metric
            previous = world.values.get(key)
            if previous is None or previous.unit != value.unit:
                missing = True
                continue
            final = value
            if op == "增加":
                final = replace(value, low=previous.low + value.low, high=previous.high + value.high)
            elif op == "减少":
                final = replace(value, low=previous.low - value.high, high=previous.high - value.low)
            if final.low < 0 or final.high > (1 if final.unit == "ratio" else 10**12):
                missing = True
                continue
            if len(updated) == MAX_WORLDS:
                return (), "SEARCH_LIMIT"
            updated.append(World({**world.values, key: final}, (*world.lineage, name)))
    return tuple(updated), "MISSING_INTERPRETATION" if missing else None


def _evaluate(world, group, limits, period):
    checks = []
    for metric, operator, bound in limits:
        values = [world.values.get((name, metric)) for name in group]
        observed = None
        if (all(value and value.unit == bound.unit for value in values)
                and (len(group) == 1 or metric in {"费用", "耗时", "工时"})):
            low, high = sum(value.low for value in values), sum(value.high for value in values)
            if high <= 10**12:
                observed = Quantity(lower=low, upper=high, unit=bound.unit, kind="assumption",
                                    source="已核对试算中的原文量值", horizon=period)
        constraint = Constraint(id="limit", label=metric, unit=bound.unit, operator=operator,
                                threshold=bound.low, source=bound.source.text, horizon=period)
        status, _ = check_constraint(constraint, observed, period)
        # The exact boundary is the supplied threshold; reverse by crossing it
        # with the relevant interval extremum and the declared strictness.
        checks.append({"metric": metric, "operator": operator, "boundary": str(bound.low), "unit": bound.unit,
                       "status": status, "limits": bound.receipt(),
                       "measurements": [value.receipt() if value else None for value in values],
                       "total": [str(observed.lower), str(observed.upper)] if observed else None})
    statuses = {item["status"] for item in checks}
    outcome = "FAIL" if "CERTAIN_FAIL" in statuses else "PASS" if statuses == {"CERTAIN_PASS"} else "UNKNOWN"
    return outcome, checks


def _comparison(world, names, metric, left_status, right_status):
    left, right = (world.values.get((name, metric)) for name in names)
    if left_status != "PASS" or right_status != "PASS" or not left or not right or left.unit != right.unit:
        return "UNKNOWN", None
    low, high = left.low - right.high, left.high - right.low
    result = names[0] if high < 0 else names[1] if low > 0 else "TIE" if low == high == 0 else "UNKNOWN"
    return result, {"difference": [str(low), str(high)], "unit": left.unit, "reversal_boundary": "0",
                    "inputs": [left.receipt(), right.receipt()]}


def _consensus(results, qualified):
    if not qualified or not results:
        return "UNKNOWN"
    return results[0] if all(result == results[0] for result in results) else "UNKNOWN"


def _question(rows, keys, edited, qualified):
    if not qualified or not edited:
        return None
    # Each yes/no question costs one turn in this deterministic fallback.
    # Compare surviving signatures and keep the largest remaining group small.
    candidates = []
    for name in sorted({row["lineage"][-1] for row in rows}):
        yes = [row for row in rows if row["lineage"][-1] == name]
        no = [row for row in rows if row["lineage"][-1] != name]
        signatures = lambda group: {tuple(row["outcomes"][key] for key in keys) for row in group}
        if no and signatures(yes) != signatures(no):
            candidates.append((max(len(signatures(yes)), len(signatures(no))), max(len(yes), len(no)), name))
    if not candidates:
        return None
    _, _, name = min(candidates)
    return {"method": "DETERMINISTIC_PARTITION", "target": name,
            "text": f"最后一次修改指「{name}」吗？请回复「是{name}」或「不是{name}」。"}


def _digest(value):
    return sha256(canonical(value).encode()).hexdigest()


def schedule_request(text):
    # Existing compiler still verifies the entire text, including commitments.
    return (text.startswith("预算") and "未来" in text and "天安排" in text
            and "必须完成" in text and "未入账" in text)


def _schedule(raw_turns, revision):
    first, *followups = raw_turns
    prefix = SCHEDULE_INTRO.match(first.text)
    offset = prefix.end() if prefix else 0
    budget_end = re.search(r"[。；;\n]", first.text[offset:])
    result = {"version": VERSION, "authority": "NONE", "scope": "HYPOTHETICAL", "admission": "NOT_ADMITTED",
              "method": {"id": "joint_schedule", "profile": "relative_day_integer_minor"},
              "binding": {"session_instance": first.session_instance, "revision": revision,
                          "authority_generation": first.authority_generation,
                          "sources": [raw.describe() for raw in raw_turns]}}
    result["binding_sha256"] = _digest(result["binding"])
    try:
        if not budget_end:
            raise ValueError
        end = offset + budget_end.start()
        clause = first.text[offset:end]
        budget_source = Source(first, offset, end)
        match = BOUND.fullmatch(MONEY_PREFIX.sub(r"\1人民币", clause.strip()))
        if not match or match["metric"] != "预算" or OP[match["op"]] != "<=":
            raise ValueError
        budget = _amount(match, budget_source)
        if budget.unit != "CNY" or budget.low != budget.high:
            raise ValueError
        fields, anchors, labels = compile_schedule(first.text[end + 1:])
        for anchor in anchors:
            anchor["start"] += end + 1
            anchor["end"] += end + 1
        tasks = tuple(ScheduleTask(task["id"], tuple(
            ScheduleMode(mode["id"], mode["release"], mode["deadline"], mode["duration"], mode["cost"], mode["goals"])
            for mode in task["modes"]), tuple(task["predecessors"])) for task in fields["tasks"])
        if any(raw.text.strip().rstrip("。！!") != CONFIRM for raw in followups):
            raise ValueError
    except ValueError:
        return {**result, "status": "UNKNOWN", "coverage": "INCOMPLETE",
                "question": {"text": "请写明人民币预算、相对天数、任务窗口、连续耗时、前置任务、必做目标及未入账支出。"}}
    result["coverage"] = "DECLARED_PROFILE"
    result["period"] = f"未来{fields['horizon']}天"
    result["readback"] = {"options": list(labels.values()), "query": "共同排程是否可行", "candidate_count": 1,
                          "limits": [clause], "candidates": [{"lineage": [], "inputs": [
                              {"option": labels.get(anchor["role"], "排程"), "metric": anchor["role"],
                               "source": anchor["source"]} for anchor in anchors]}]}
    result["inputs"] = {"schedule": fields, "budget_minor": int(budget.low * 100),
                        "budget_source": budget_source.receipt(), "anchors": anchors}
    if not followups:
        return {**result, "status": "NEEDS_CONFIRMATION", "question": {"text": f"核对后，请回复「{CONFIRM}」。"}}
    # The same exact solver supplies both the witness and the minimum required
    # budget. A bound above all possible task costs removes the cash restriction
    # without removing time windows, occupied slots, or dependency checks.
    maximum = sum(max(mode.cost for mode in task.modes) for task in tasks)
    try:
        witness = solve_joint_schedule(ScheduleProblem(fields["horizon"], maximum, fields["required_goals"],
                                                       tasks, tuple(fields["fixed_slots"])))
    except (ValueError, ScheduleSearchLimit):
        return {**result, "status": "UNKNOWN", "coverage": "METHOD_INCOMPLETE",
                "question": {"text": "排程依赖待核对，或本次搜索已达上限。"}}
    threshold = witness.cost + fields["committed_minor"] if witness else None
    passes = threshold is not None and result["inputs"]["budget_minor"] >= threshold
    return {**result, "status": "INVARIANT", "outcomes": {"@joint": "PASS" if passes else "FAIL"},
            "schedule": {"reason": "FEASIBLE" if passes else "CASH_SHORTFALL" if witness else "TIME_OR_DEPENDENCY",
                         "minimum_budget_minor": threshold, "witness": [
                             {"task": labels[slot.task_id], "mode": slot.mode_id, "first_day": slot.start + 1,
                              "last_day": slot.end} for slot in witness.placements] if passes else None}}


# Lexical roles compose with the same amount, interval and object grammar used
# by the explicit entry. Preserve the complete source span for each rewrite.
PERIOD_WORDS = {"这周": "本周", "这个月": "本月", "下个月": "下月", "这星期": "本周"}
LIMIT_WORDS = {"最多": "最多", "上限是": "最多", "只有": "最多", "不超过": "不超过"}
COST_WORDS = {"需要花": "费用", "要花": "费用", "花": "费用", "需要用时": "耗时"}
JOINT_WORDS = ("能一起安排吗", "可以一起做吗", "能同时安排吗")
COUNTED = re.compile(AMOUNT)


def _opening(text):
    text = text.removeprefix("我")
    for word in (*PERIOD_WORDS, *PERIOD.split("|")):
        if text.startswith(word):
            return PERIOD_WORDS.get(word, word), text[len(word):].strip()
    return None, text


def _surface(text):
    text = MONEY_PREFIX.sub(r"\1人民币", text)
    for word in JOINT_WORDS:
        if text.endswith(word):
            return text[:-len(word)] + "能否一起做"
    for role in ("预算", "时间"):
        if text.startswith(role):
            rest = text[len(role):]
            for word, operator in LIMIT_WORDS.items():
                if rest.startswith(word):
                    return role + operator + rest[len(word):]
            if COUNTED.fullmatch(rest):
                return role + "最多" + rest
    if not VALUE.fullmatch(text):
        for word, metric in COST_WORDS.items():
            subject, verb, amount = text.partition(word)
            if verb and subject and COUNTED.fullmatch(amount):
                return subject + metric + amount
    return text


def original_entry(text):
    """Only route a decision question. No implicit confirmation."""
    if INTRO.match(text):
        return True
    clauses = [m[0].strip() for m in PARTS.finditer(text)]
    if not clauses or len(text.encode()) > MAX_BYTES:
        return False
    period, clauses[0] = _opening(clauses[0])
    return bool(period and QUERY.fullmatch(_surface(clauses[-1]))
                and any(BOUND.fullmatch(_surface(c)) for c in clauses))


def query_entry(text):
    from .portfolio_language import accepts as portfolio_entry
    if portfolio_entry(text):
        return True
    from .cognition import compose
    from .joint_plan import ENTRY
    from .semantic_compiler import accepts
    from .horizon import INTRO as horizon_intro
    return (bool(horizon_intro.match(text)) or bool(ENTRY.match(text)) or original_entry(text)
            or compose(RawTurn(text, "0"*32, 1, 0, 0)) is not None
            or len(text.encode()) <= MAX_BYTES and (accepts(text) or schedule_request(text)))


def replay(raw_turns, *, revision, model_diagnostics=True, legacy=False, hybrid=False, historical=False, frontier=None):
    """Replay only an explicitly scoped what-if conversation from verified raw turns."""
    coverage, period, limits, aliases, query = [], None, [], {}, None
    guards = []
    parents: list[ScenarioParent] = []
    preferences = []
    transitions = []
    diagnostics = []
    worlds = (World({}),)
    journal = []
    evidence = []
    closed = False
    source_issue = None
    if not raw_turns:
        return {"version": VERSION, "status": "UNKNOWN", "coverage": "CURRENT_SOURCE_REQUIRED", "authority": "NONE"}
    if not legacy and any(
        raw.session_instance != raw_turns[0].session_instance
        or raw.authority_generation != raw_turns[0].authority_generation
        or raw.turn_index != i or raw.revision > revision
        or raw.revision <= (raw_turns[i - 1].revision if i else 0)
        for i, raw in enumerate(raw_turns)
    ):
        return {"version": VERSION, "status": "UNKNOWN", "coverage": "SOURCE_MISMATCH", "authority": "NONE"}
    from .joint_plan import ENTRY, evaluate
    joint = not legacy and ENTRY.match(raw_turns[0].text)
    start = 0 if joint else max((index for index, raw in enumerate(raw_turns) if INTRO.match(raw.text)), default=0)
    raw_turns = raw_turns[start:]
    if len(raw_turns) > MAX_QUERY_TURNS or sum(len(raw.text.encode()) for raw in raw_turns) > MAX_BYTES:
        return {"version": VERSION, "status": "UNKNOWN", "coverage": "SEARCH_LIMIT", "authority": "NONE",
                "question": {"text": "试算内容已达上限，请缩小本次试算范围。"}}
    if any(raw.text.strip().rstrip("。！!") in {"停止试算", "撤回试算"} for raw in raw_turns):
        return {"version": VERSION, "status": "WITHDRAWN", "authority": "NONE"}
    from .semantic_compiler import accepts, compile_trial
    from .horizon import INTRO as horizon_intro, conversation
    from . import portfolio_language
    if not legacy and not historical and portfolio_language.accepts(raw_turns[0].text):
        result = portfolio_language.conversation(raw_turns, frontier=frontier)
        result["binding_sha256"] = _digest([revision, [raw.describe() for raw in raw_turns], result])
        return result
    if not legacy and not historical and horizon_intro.match(raw_turns[0].text):
        result = conversation(raw_turns)
        result["binding_sha256"] = _digest([revision, [raw.describe() for raw in raw_turns], result])
        return result
    if joint:
        result = evaluate(raw_turns, CONFIRM)
        # Legacy receipts hashed the original catalogue defaults. Live trial units
        # remain unspecified until an actual currency declaration is available.
        if not historical:
            for step in result.get("derivations", []):
                method = step.get("method", {})
                if method.get("units") == ("CNY", "min"):
                    method["units"] = ("UNKNOWN", "min")
        if result["status"] == "UNKNOWN" and not result.get("worlds") and any(
            e.get("candidates") == [] for e in result["semantic_ir"]["events"]
        ):
            alternative = compile_trial(raw_turns, CONFIRM, global_search=True)
            if alternative["status"] != "UNKNOWN":
                result = alternative
        result["binding_sha256"] = _digest([revision, [raw.describe() for raw in raw_turns], result])
        return result
    if SCHEDULE_INTRO.match(raw_turns[0].text) or not legacy and schedule_request(raw_turns[0].text):
        return _schedule(raw_turns, revision)
    from .cognition import compose
    reading = None
    if not legacy and not INTRO.match(raw_turns[0].text):
        reading = compose(raw_turns[0], hybrid)
        if not reading and not original_entry(raw_turns[0].text) and accepts(raw_turns[0].text):
            if historical:
                result = compile_trial(raw_turns, CONFIRM, global_search=True)
            elif frontier is None:
                result = compile_trial(raw_turns, CONFIRM)
            else:
                result = compile_trial(raw_turns, CONFIRM, frontier=frontier)
            result["binding_sha256"] = _digest([revision, [raw.describe() for raw in raw_turns], result])
            return result
        if reading:
            period = reading.period
            evidence.append(reading.anchor.receipt())
    for raw in raw_turns:
        subject = None
        # Qualification is a separate, explicit turn following the displayed read-back.
        text = raw.text.strip().rstrip("。！!")
        if text == CONFIRM:
            evidence.append(Source(raw, 0, len(raw.text)).receipt())
            confirmation = evidence[-1]
            closed = True
            continue
        if not legacy and text in {"退出假设", "返回原条件", "丢弃假设", "返回上一层"}:
            if not parents:
                coverage.append(Source(raw, 0, len(raw.text)).receipt())
                continue
            depth = 0 if text == "返回原条件" else len(parents) - 1
            (worlds, source_issue, journal, guards, query, coverage, aliases, limits,
             period, preferences, _) = parents[depth]
            del parents[depth:]
            transitions.append({"depth": depth, "exit": raw.describe()})
            evidence.append(Source(raw, 0, len(raw.text)).receipt())
            closed = False
            continue
        if parents and text == "沿用假设" and source_issue == "SCENARIO_SCOPE_REQUIRED":
            source_issue = None
            evidence.append(Source(raw, 0, len(raw.text)).receipt())
            closed = False
            continue
        followup = text.startswith("是") and text[1:] in aliases
        exclusion = EXCLUDE.fullmatch(text)
        if (followup or exclusion) and closed and journal and not coverage and not source_issue:
            name = text[1:] if followup else exclusion["name"]
            if name not in {world.lineage[-1] for world in worlds}:
                source_issue = "UNSUPPORTED_ANSWER"
            else:
                worlds = tuple(world for world in worlds if (world.lineage[-1] == name) == followup)
                evidence.append(Source(raw, 0, len(raw.text)).receipt())
            continue
        if RETRACT.fullmatch(text) and journal and (not parents or len(journal) > len(parents[-1].journal) + 1):
            worlds, source_issue, checkpoint, guard_count = journal.pop()
            del evidence[checkpoint:]
            del guards[guard_count:]
            evidence.append(Source(raw, 0, len(raw.text)).receipt())
            closed = False
            continue
        closed = False
        previous_end = None
        current_query = False
        guarded_edit = False
        count = 0
        normalized = dict(reading.clauses) if reading and raw is raw_turns[0] else {}
        for source in normalized or _scope(raw):
            count += 1
            if count > MAX_CLAUSES:
                source_issue = "SEARCH_LIMIT"
                break
            if previous_end is None or any(char in "。；;！？!?\n" for char in raw.text[previous_end:source.start]):
                subject = None
            previous_end = source.end
            text = MONEY_PREFIX.sub(r"\1人民币", source.text)
            text = normalized.get(source, text)
            evidence.append(source.receipt())
            if not legacy:
                if not period and not aliases and not limits:
                    anchor, tail = _opening(text)
                    if anchor and tail and BOUND.fullmatch(_surface(tail)):
                        period, text = anchor, tail
                    elif anchor and not tail:
                        text = anchor
                text = _surface(text)
                if text.startswith("我更喜欢") and text[4:] in aliases:
                    preferences.append({"option": text[4:], "source": source.receipt(), "authority": "NONE"})
                    continue
            conditional = text.startswith(("如果", "假如") if legacy else ("如果", "假如", "假设"))
            if conditional and not legacy:
                parent_id = parents[-1].branch_id if parents else 0
                parents.append(ScenarioParent(
                    worlds, source_issue, journal.copy(), guards.copy(), query, coverage.copy(),
                    {k: v.copy() for k, v in aliases.items()}, limits.copy(), period, preferences.copy(),
                    len(transitions) + 1,
                ))
                transitions.append({"depth": len(parents), "condition": source.receipt(),
                                    "parent": parent_id,
                                    "id": len(transitions) + 1, "expires": "EXIT_OR_SESSION_END"})
            if conditional:
                text = text[2:]
            if not legacy and not EDIT.fullmatch(text):
                # Infer a missing metric only from one unambiguous existing attribute.
                for name in aliases:
                    metrics = {m for w in worlds for n, m in w.values if n == name}
                    if len(metrics) == 1 and text.startswith(name) and text[len(name):].startswith(("增加", "减少")):
                        text = name + next(iter(metrics)) + text[len(name):]
                        break
            if not legacy and text.startswith(("它的", "它")) and worlds:
                recent = {w.lineage[-1] for w in worlds if w.lineage}
                target = subject or (next(iter(recent)) if len(recent) == 1 else None)
                if target and EDIT.fullmatch(target + text[1:]):
                    text = target + text[1:]
            scoped = bool(parents and text.startswith("情景内"))
            if scoped:
                text = text[3:]
                if not QUERY.fullmatch(text):
                    coverage.append(source.receipt())
                    continue
            consequent = text.startswith("那么")
            if consequent:
                text = text[2:]
            if ((conditional and ((legacy and guarded_edit) or not EDIT.fullmatch(text)))
                    or (consequent and (not guarded_edit or not QUERY.fullmatch(text)))
                    or (raw.text[source.end:].lstrip().startswith(("?", "？")) and not QUERY.fullmatch(text))):
                coverage.append(source.receipt())
                continue
            if period is None and not aliases and not limits and re.fullmatch(PERIOD, text):
                period = text
            elif (match := BOUND.fullmatch(text)) and not journal:
                try:
                    metric = _metric(match["metric"])
                    bound = _amount(match, source)
                    if bound.low != bound.high or not _valid_unit(metric, bound.unit) or (
                        bound.unit == "ratio" and bound.high > 1
                    ):
                        raise ValueError("Unknown bound")
                    limits.append((metric, OP[match["op"]], bound))
                except ValueError:
                    coverage.append(source.receipt())
            elif (match := ALIAS.fullmatch(text)) and match["name"] in aliases and not journal:
                aliases[match["name"]].add(match["alias"])
            elif (match := EDIT.fullmatch(text)) and aliases:
                journal.append((worlds, source_issue, len(evidence) - 1, len(guards)))
                if conditional:
                    guarded_edit = True
                    guards.append(source)
                try:
                    value = _amount(match, source)
                    metric = _metric(match["metric"])
                    if not _valid_unit(metric, value.unit):
                        raise ValueError("Unknown dimension")
                    domains = [_targets(match["target"], world, aliases) for world in worlds]
                    worlds, issue = _apply(worlds, domains, metric, match["op"], value)
                    if conditional and not legacy:
                        transitions[-1]["edit"] = {
                            "targets": sorted({name for domain in domains for name in domain}),
                            "metric": metric, "op": match["op"], "quantity": value.receipt(),
                            "depends_on": [v.source.receipt() for w, domain in zip(parents[-1].worlds, domains)
                                           for name in domain if (v := w.values.get((name, metric)))],
                        }
                    source_issue = source_issue or issue
                    if worlds and model_diagnostics:
                        score, diagnostic = _rank(source, text, match)
                        diagnostics.append(diagnostic)
                        worlds = tuple(replace(world, score=score) for world in worlds)
                except ValueError:
                    source_issue = source_issue or "UNSUPPORTED_EDIT"
            elif (match := VALUE.fullmatch(text)) and not journal:
                subject = match["name"] or subject
                if not legacy and subject:
                    if subject.startswith(("不", "没有", "可能", "估计", "据说", "若", "预计")) or "说" in subject:
                        coverage.append(source.receipt())
                        continue
                    owners = [n for n in aliases if subject == n or subject in aliases[n]]
                    if len(owners) > 1:
                        coverage.append(source.receipt())
                        continue
                    if owners:
                        subject = owners[0]
                try:
                    value = _amount(match, source)
                    metric = _metric(match["metric"])
                    if (not subject or subject in REFS or (subject, metric) in worlds[0].values
                            or not _valid_unit(metric, value.unit) or value.unit == "ratio" and value.high > 1):
                        raise ValueError("Unresolved entity, dimension or duplicate evidence")
                    aliases.setdefault(subject, set())
                    worlds = (World({**worlds[0].values, (subject, metric): value}),)
                except ValueError:
                    coverage.append(source.receipt())
            elif match := QUERY.fullmatch(text):
                if parents and not guarded_edit and not scoped and not coverage:
                    source_issue = source_issue or "SCENARIO_SCOPE_REQUIRED"
                if current_query or guarded_edit != consequent:
                    coverage.append(source.receipt())
                current_query = True
                query = (match["names"], match["kind"], source)
            else:
                coverage.append(source.receipt())
        if not count and not legacy:
            source_issue = "UNSUPPORTED_ANSWER"
        if guarded_edit and not current_query and (legacy or not query):
            coverage.append(guards[-1].receipt())
    binding = {"session_instance": raw_turns[-1].session_instance, "revision": revision,
               "authority_generation": raw_turns[-1].authority_generation, "evidence": evidence,
               "context": [period, sorted(aliases), query[2].receipt() if query else None]}
    result = {"version": VERSION, "authority": "NONE", "scope": "HYPOTHETICAL",
              "admission": "NOT_ADMITTED", "binding": binding, "binding_sha256": _digest(binding),
              "method": {"id": METHOD.model_id, "version": METHOD.version},
              "unknown_sources": coverage, "coverage": source_issue or ("INCOMPLETE" if coverage else "DECLARED_PROFILE")}
    if preferences:
        result["preferences"] = preferences
    if transitions:
        result["scenario"] = {"depth": len(parents), "history": transitions}
    if diagnostics:
        result["model_proposals"] = diagnostics
    profile = period and limits and query and worlds and not coverage and not source_issue
    if source_issue == "SCENARIO_SCOPE_REQUIRED":
        return {**result, "status": "UNKNOWN", "question": {
            "text": "要沿用假设还是返回原条件？请回复「沿用假设」或「返回原条件」。"}}
    if not profile:
        return {**result, "status": "UNKNOWN", "question": {"text": (
            "请把未识别的条件改写为明确的方案、数值、单位和时间范围。金额请写明币种。"
            if coverage or source_issue else "请说明时间范围、硬上限、方案数值及要试算的问题。")}}
    expression, kind, _ = query
    comparison = kind in COST or kind == "哪个更省时间"
    names = _query_names(expression, aliases)
    if not names or comparison and len(names) != 2 or kind in JOINT and len(names) < 2:
        return {**result, "status": "UNKNOWN", "question": {"text": "请写明本次对比或合算的不同方案名称。"}}
    result["period"] = period
    result["readback"] = {"options": list(aliases), "query": query[2].text,
                          "limits": [bound.source.text for _, _, bound in limits],
                          "conditions": [guard.text for guard in guards],
                          "group": list(names), "candidate_count": len(worlds),
                          "candidates": [{"lineage": list(world.lineage),
                              "inputs": [{"option": name, "metric": metric, "source": value.source.text,
                                          "value": value.receipt()}
                                         for (name, metric), value in world.values.items()]} for world in worlds]}
    if reading:
        from .cognitive_rules import representation, dispatch
        result["semantic_ir"] = representation(reading, worlds, limits, names, kind, period, closed,
                                               query[2], guards, preferences)
    if not closed:
        return {**result, "status": "NEEDS_CONFIRMATION", "question": {"text": f"核对所列条件后，请回复「{CONFIRM}」。"}}
    groups = {name: (name,) for name in names}
    if kind in JOINT:
        groups["@joint"] = names
    rows = []
    for world in worlds:
        outcomes, checks = {}, {}
        for key, group in groups.items():
            if reading:
                outcomes[key], checks[key], trace = dispatch(
                    world, group, limits, period, result["semantic_ir"]["intent"], confirmation)
                result.setdefault("derivations", []).append({"group": key, "rules": trace})
            else:
                outcomes[key], checks[key] = _evaluate(world, group, limits, period)
        if comparison:
            metric = "费用" if kind in COST else "耗时"
            outcomes["@comparison"], checks["@comparison"] = _comparison(world, names, metric, *(outcomes[n] for n in names))
        rows.append({"lineage": world.lineage, "score": world.score, "outcomes": outcomes, "checks": checks})
    if not legacy:
        for row in rows:
            for checks in row["checks"].values():
                if not isinstance(checks, list):
                    continue
                for check in checks:
                    if check.get("total") and check["operator"] == "<=":
                        slack = Decimal(check["boundary"]) - Decimal(check["total"][1])
                        check["worst_slack"] = str(slack)
                        check["required_increase"] = str(max(0, -slack))
    keys = tuple(rows[0]["outcomes"])
    outcomes = {key: _consensus([row["outcomes"][key] for row in rows], True) for key in keys}
    if parents and kind in JOINT:
        # Compare only qualified parents with the same explicit group and
        # limits. This is an assumption comparison under the current readback.
        result["scenario"]["ancestor_joint"] = [p.joint(names, limits, period) for p in parents]
    requested = ("@joint",) if kind in JOINT else ("@comparison",) if comparison else names
    if reading:
        result["explanations"] = [
            f"{'合计' if key == '@joint' else key} · {item['metric']} "
            + (" 至 ".join(dict.fromkeys(item["total"])) if item["total"] else "缺少同单位数据")
            + f" {item['unit']}，要求 {item['operator']} {item['boundary']}，"
            + {"CERTAIN_PASS": "符合", "CERTAIN_FAIL": "违反"}.get(item["status"], "待核实")
            for row in rows for key in requested for item in (row["checks"].get(key) or [])
            if key != "@comparison"]
    invariant = all(outcomes[key] != "UNKNOWN" for key in requested)
    question = _question(rows, requested, bool(journal), True)
    if not question and not invariant:
        question = {"text": "可补充缺少的同口径数值，或缩小跨过上限的区间后重算。"}
    return {**result, "status": "INVARIANT" if invariant else "PARTIAL",
            "outcomes": outcomes, "candidates": rows, "question": question}


def archive_query(raw_turns, revision, *, legacy=False, prior=False):
    """Recalculate a stored snapshot without loading models or minting authority."""
    result = replay(raw_turns, revision=revision, model_diagnostics=False, legacy=legacy, historical=True)
    if not legacy and not prior:
        current = replay(raw_turns, revision=revision, model_diagnostics=False)
        ir = current.get("semantic_ir", {})
        if "cg08" in ir or ir.get("version") in ("cg08/1", "cg09/1"):
            result = dict(current, version="1.5.0")
    if result["status"] not in {"INVARIANT", "PARTIAL"}:
        raise ValueError("请先核对并完成本次试算。")
    return {"version": VERSION if legacy else result["version"] if result["version"] in ("1.3.0", "1.4.0", "1.5.0") else "1.2.0" if "semantic_ir" in result else "1.1.0", "scope": "HISTORICAL_AUDIT_ONLY", "authority": "NONE",
            "context": {"revision": revision, "turns": [
                {"text": raw.text, **raw.describe()} for raw in raw_turns]},
            "result_sha256": _digest(result), "outcomes": result["outcomes"]}


def replay_archive(audit, original_question):
    if not isinstance(audit, dict) or audit.get("version") not in (VERSION, "1.1.0", "1.2.0", "1.3.0", "1.4.0", "1.5.0"):
        raise ValueError("Unsupported historical query version")
    context = audit.get("context")
    if not isinstance(context, dict) or set(context) != {"revision", "turns"}:
        raise ValueError("Invalid historical query context")
    revision, rows = context["revision"], context["turns"]
    if (not isinstance(rows, list) or not (1 if audit["version"] in ("1.4.0", "1.5.0") else 2) <= len(rows) <= MAX_QUERY_TURNS
            or type(revision) is not int or not 1 <= revision <= 1_000_000):
        raise ValueError("Invalid historical query source count")
    raw_turns = []
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            raise ValueError("Invalid historical query turn")
        text, sid, generation, rev = (row.get(key) for key in ("text", "session_instance", "authority_generation", "revision"))
        if (not isinstance(text, str) or not text or len(text.encode()) > MAX_BYTES or not isinstance(sid, str)
                or not re.fullmatch("[a-f0-9]{32}", sid) or type(generation) is not int or generation < 0
                or type(rev) is not int or not (raw_turns[-1].revision if index else 0) < rev <= revision
                or index and (sid, generation) != (raw_turns[0].session_instance, raw_turns[0].authority_generation)):
            raise ValueError("Invalid historical query source identity")
        raw = RawTurn(text, sid, rev, index, generation)
        if row != {"text": text, **raw.describe()}:
            raise ValueError("Historical query source mismatch")
        raw_turns.append(raw)
    if (raw_turns[0].text != original_question or not query_entry(original_question)
            or sum(len(raw.text.encode()) for raw in raw_turns) > MAX_BYTES
            or canonical(audit) != canonical(archive_query(raw_turns, revision, legacy=audit["version"] == VERSION, prior=audit["version"] != "1.5.0"))):
        raise ValueError("Historical query receipt mismatch")
    return {"scope": "HISTORICAL_AUDIT_ONLY", "authority": "NONE", "status": "REPRODUCED",
            "outcomes": audit["outcomes"], "result_sha256": audit["result_sha256"]}


def schedule_adjustment(text, currency, digits):
    """Scoped additional expense only. Never add a hypothetical cash receipt."""
    value = text.strip().rstrip("。？！!?")
    if not value.startswith(("如果", "假设", "假如")):
        return None
    value = value[2:]
    for prefix in ("另有支出", "多花", "增加支出"):
        if value.startswith(prefix):
            match = COUNTED.fullmatch(MONEY_PREFIX.sub(r"\1人民币", value[len(prefix):]))
            if match and match["unit"] in UNITS and UNITS[match["unit"]][0] == currency and currency in MONEY:
                amount = _qualified_number(match["low"])
                if amount is not None and not match["high"]:
                    minor = Decimal(amount).scaleb(digits)
                    if minor == minor.to_integral_value() and 0 <= minor <= 10**12:
                        return int(minor)
    return None
