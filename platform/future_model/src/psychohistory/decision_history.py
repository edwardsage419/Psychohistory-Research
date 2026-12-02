"""Exact local budget references with immutable option and civil-month identities."""

from datetime import date
from decimal import Decimal
from hashlib import sha256
import re
from typing import Annotated, Literal

from pydantic import ConfigDict, Field, StringConstraints, model_validator

from .contracts import canonical
from .decision_cognition import confirmation_question, dependent_source_qualifier, leading_source_qualifier
from .decision_language import _BRANCH_MARKER, _GUARD_OPENERS, _SENTENCE_ENDS, _parts
from .decision_resources import NonnegativeMoney
from .decision_state import Identity, InputModel, Key, Text


class CalendarReference(InputModel):
    """The service date used to interpret one immutable source turn."""

    model_config = ConfigDict(frozen=True)
    basis: Literal["SERVICE_UTC_DATE"] = "SERVICE_UTC_DATE"
    day: Annotated[str, StringConstraints(pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")]
    source_revision: int = Field(strict=True, ge=1)

    @model_validator(mode="after")
    def validate_day(self):
        date.fromisoformat(self.day)
        return self


class CalendarMonthSource(InputModel):
    model_config = ConfigDict(frozen=True)
    source: Text
    start: int = Field(strict=True, ge=0)
    end: int = Field(strict=True, gt=0)

    def matches(self, text):
        return self.end - self.start == len(self.source) and text[self.start:self.end] == self.source


class BudgetKey(InputModel):
    model_config = ConfigDict(frozen=True)
    option_id: Key
    period: Annotated[str, StringConstraints(pattern=r"^[0-9]{4}-(?:0[1-9]|1[0-2])$")]
    metric: Literal["budget"] = "budget"
    unit: Literal["CNY"] = "CNY"


class HistoricalBinding(InputModel):
    model_config = ConfigDict(frozen=True)
    session_instance: Identity
    authority_generation: int = Field(strict=True, ge=0)
    grant_sha256: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")] | None = None
    start: int = Field(strict=True, ge=0)
    end: int = Field(strict=True, gt=0)
    keys: tuple[BudgetKey, ...] = Field(min_length=1, max_length=2)
    thresholds: tuple[NonnegativeMoney, NonnegativeMoney] | None = None
    month_sources: tuple[CalendarMonthSource, ...] | None = Field(default=None, exclude_if=lambda value: value is None)

    @model_validator(mode="after")
    def check_scope(self):
        if (self.start >= self.end or (len(self.keys) == 2) != (self.thresholds is not None)
                or self.month_sources is not None and len(self.month_sources) != len(self.keys)):
            raise ValueError("历史引用需要完整的原文区间和数量作用域。")
        return self


class HistoricalUse(InputModel):
    model_config = ConfigDict(frozen=True)
    revision: int = Field(strict=True, ge=1)
    dependency_ids: tuple[Identity, Identity]


_PERIOD = r"本月|下月|[0-9]{4}年(?:1[0-2]|0?[1-9])月"
RELATIVE_BUDGET_MONTHS = {"本月", "下月"}
_AMOUNT = r"[0-9]{1,12}(?:\.[0-9]{1,8})?|1000000000000(?:\.0{1,8})?"
_BUDGET_REFERENT = re.compile(r"^(?:这|那|此|该)(?:笔|个|项)?预算(?:金额|数额|数字|记录)?\s*")


def budget_month(text, today):
    if not re.fullmatch(_PERIOD, text):
        return None
    if text == "本月":
        return today.isoformat()[:7]
    if text == "下月":
        month = today.month + 1 if today.month < 12 else 1
        year = today.year + (today.month == 12)
        return date(year, month, 1).isoformat()[:7] if year <= 9999 else None
    year, month = text.rstrip("月").split("年")
    return f"{year}-{int(month):02}" if int(year) else None


def _amount(text):
    return format(Decimal(text).normalize(), "f")


def _qualified_sentence(text, source, start, before, after):
    if text[start + len(source):].lstrip().startswith(("?", "？")) or leading_source_qualifier(before):
        return True
    if _GUARD_OPENERS.match(before) and not _BRANCH_MARKER.search(before) and not any(mark in before for mark in "，,"):
        return True
    first = next(_parts(after, "，,", protect_groups=True), None)
    if not first:
        return False
    predicate = _BUDGET_REFERENT.sub("", first[0], count=1)
    return confirmation_question(predicate) or dependent_source_qualifier(predicate)


def draft_historical(text, options, today, raw_revision, *, instance, generation, grant_sha256, resolve_pair=None,
                     reported_spans=()):
    """Bind only complete bounded clauses to the option order seen in this turn."""
    if "预算" not in text:
        return []
    labels = {item["label"]: item["id"] for item in options}
    order = list(labels.values())
    aliases = [*labels, "前者", "后者"]
    reference = "|".join(re.escape(value) for value in sorted(aliases, key=len, reverse=True))
    def quantity(prefix=""):
        return rf"(?P<{prefix}ref>{reference})(?P<{prefix}period>{_PERIOD})预算"

    measure = re.compile(rf"{quantity()}(?:是|为|：|:)\s*(?P<value>{_AMOUNT})元")
    rule = re.compile(rf"如果{quantity()}超过(?P<value>{_AMOUNT})元[，,]\s*那么{quantity('other_')}"
                      rf"(?:不得超过|不能超过|不超过)(?P<limit>{_AMOUNT})元")

    def key(reference_text, period_text, offset):
        option = labels.get(reference_text)
        if reference_text in {"前者", "后者"}:
            if option:
                return None
            pair = order if resolve_pair is None else [labels.get(name) for name in (resolve_pair(offset) or ())]
            option = pair[int(reference_text == "后者")] if len(pair) == 2 else None
        period = budget_month(period_text, today)
        return BudgetKey(option_id=option, period=period) if option and period else None

    drafts = []
    sentences = list(_parts(text, _SENTENCE_ENDS, protect_groups=True))
    for index, (source, start) in enumerate(sentences):
        if any(first < start + len(source) and start < end for first, end in reported_spans):
            continue
        found_rule = rule.fullmatch(source)
        matched = found_rule or measure.fullmatch(source)
        if not matched:
            continue
        before = sentences[index - 1][0] if index else ""
        after = sentences[index + 1][0] if index + 1 < len(sentences) else ""
        if _qualified_sentence(text, source, start, before, after):
            continue
        first = key(matched["ref"], matched["period"], start)
        second = key(matched["other_ref"], matched["other_period"], start) if found_rule else None
        if first is None or found_rule and second is None:
            continue
        value = _amount(matched["value"])
        keys = (first, second) if found_rule else (first,)
        thresholds = (value, _amount(matched["limit"])) if found_rule else None
        period_groups = ("period", "other_period") if found_rule else ("period",)
        month_sources = (tuple(CalendarMonthSource(source=matched[group], start=matched.start(group), end=matched.end(group))
                               for group in period_groups)
                         if any(matched[group] in RELATIVE_BUDGET_MONTHS for group in period_groups) else None)
        binding = HistoricalBinding(session_instance=instance, authority_generation=generation,
                                    grant_sha256=grant_sha256, start=start, end=start + len(source),
                                    keys=keys, thresholds=thresholds, month_sources=month_sources)
        scope = f"budget:{first.option_id}:{first.period}:{grant_sha256 or 'local'}"
        if found_rule:
            scope = f"budget-rule:{raw_revision}:{start}:{start + len(source)}"
        drafts.append({
            "kind": "assumption" if found_rule else "fact",
            "role": "historical_condition" if found_rule else "historical_budget",
            "field": "historical_condition" if found_rule else "historical_budget",
            "subject": "" if found_rule else next(label for label, identifier in labels.items()
                                                   if identifier == first.option_id),
            "source": source, "value": "超过 → 不超过" if found_rule else value, "unit": "CNY",
            "metadata": {"scope": scope, "history": binding},
        })
    return drafts


def _binding(claim):
    return (claim.get("metadata") or {}).get("history")


def resolve_historical(rule, claims, options, *, instance, generation, grant_sha256):
    binding = _binding(rule)
    if (binding["session_instance"], binding["authority_generation"], binding["grant_sha256"]) != (
        instance, generation, grant_sha256,
    ):
        return "UNKNOWN_GRANT", None
    if not all(key["option_id"] in options and options[key["option_id"]]["status"] == "CONFIRMED"
               for key in binding["keys"]):
        return "UNKNOWN_ENTITY", None
    values = []
    for key in binding["keys"]:
        matches = [claim for claim in claims if claim["kind"] == "historical_budget"
                   and claim["status"] not in {"DISMISSED", "WITHDRAWN", "SUPERSEDED"}
                   and _binding(claim)["keys"] == [key]
                   and all(_binding(claim)[field] == binding[field]
                           for field in ("session_instance", "authority_generation", "grant_sha256"))]
        if not matches or any(claim["status"] not in {"USER_CONFIRMED", "EXTERNALLY_VERIFIED"} for claim in matches):
            return "UNKNOWN_MISSING_EVIDENCE", None
        values.append(matches[-1])
    first, second = values
    limit, ceiling = map(Decimal, binding["thresholds"])
    result = "INACTIVE" if Decimal(first["value"]) <= limit else "PASS" if Decimal(second["value"]) <= ceiling else "FAIL"
    return result, (first["id"], second["id"])


def historical_rules(claims, options, today, revision, *, instance, generation, grant_sha256):
    descriptions = []
    for claim in claims:
        if claim["kind"] != "historical_condition":
            continue
        binding = _binding(claim)
        status = claim["status"]
        dependency_ids = None
        if status in {"USER_CONFIRMED", "EXTERNALLY_VERIFIED"}:
            status, dependency_ids = resolve_historical(claim, claims, options, instance=instance,
                                                        generation=generation, grant_sha256=grant_sha256)
            use = (claim.get("historical_uses") or [None])[-1]
            if dependency_ids is not None and (use is None or use["revision"] != revision
                                              or use["dependency_ids"] != list(dependency_ids)):
                status, dependency_ids = "CARRY_FORWARD_REQUIRED", None
        month = today.isoformat()[:7]
        periods = [key["period"] for key in binding["keys"]]
        applicability = "HISTORICAL_ONLY" if max(periods) < month else "REVIEW_ONLY"
        description = {
            "claim_id": claim["id"], "source": claim["source"], "source_revision": claim["source_revision"],
            "keys": binding["keys"], "thresholds": binding["thresholds"], "status": status,
            "dependency_ids": list(dependency_ids or ()), "applicability": applicability,
            "authority": "NONE", "purpose": "historical_review", "session_instance": instance,
            "authority_generation": generation, "grant_sha256": grant_sha256, "revision": revision,
        }
        descriptions.append({**description, "receipt_sha256": sha256(canonical(description).encode()).hexdigest()})
    return descriptions
