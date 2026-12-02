"""Read-only calendar evidence retained outside derived decision analysis."""

import re
from typing import Literal

from pydantic import ConfigDict, Field, TypeAdapter, model_validator

from .decision_evidence import MAX_CLAIMS, TardinessBinding, check_calendar_months
from .decision_history import CalendarReference, HistoricalBinding
from .decision_resources import NonnegativeMoney
from .decision_state import Identity, InputModel, Text, TextLine
from .decision_tardiness import TARDINESS_FIELD, calendar_tardiness_days, tardiness_subject


_HISTORICAL_FIELDS = {"historical_budget", "historical_condition"}
_MONEY = TypeAdapter(NonnegativeMoney)
_SOURCE_FIELDS = ("id", "field", "subject", "value", "unit", "source", "status", "source_revision")


class CalendarEvidence(InputModel):
    model_config = ConfigDict(frozen=True)
    id: Identity
    field: Literal["historical_budget", "historical_condition", "open_quantity:迟到天数"]
    subject: TextLine
    value: Text
    unit: Text
    source: Text
    status: Literal["USER_CONFIRMED", "EXTERNALLY_VERIFIED", "SUPERSEDED", "WITHDRAWN", "UNKNOWN", "CONFLICT",
                    "INCOMPARABLE", "OBSOLETE"]
    source_revision: int = Field(strict=True, ge=1)
    calendar_reference: CalendarReference
    binding: HistoricalBinding | TardinessBinding

    @model_validator(mode="after")
    def validate_source(self):
        if self.calendar_reference.source_revision != self.source_revision:
            raise ValueError("Calendar evidence refers to a different source revision")
        check_calendar_months(self.source, self.binding, self.calendar_reference)
        if self.field == TARDINESS_FIELD:
            if (not isinstance(self.binding, TardinessBinding)
                    or self.subject != tardiness_subject(self.binding.month, self.binding.mode)
                    or not re.fullmatch(r"[0-9]{1,2}", self.value)
                    or not calendar_tardiness_days(self.binding.month, self.value, self.unit)):
                raise ValueError("Invalid calendar evidence for late arrival")
        else:
            conditional = self.field == "historical_condition"
            if (not isinstance(self.binding, HistoricalBinding) or self.unit != "CNY"
                    or self.binding.end - self.binding.start != len(self.source)
                    or conditional != (self.binding.thresholds is not None)
                    or conditional == bool(self.subject)):
                raise ValueError("Invalid calendar evidence for a historical budget")
            if not conditional:
                _MONEY.validate_python(self.value)
            elif self.value != "超过 → 不超过":
                raise ValueError("Invalid historical comparison")
        return self


def calendar_sources(analysis):
    conversation = analysis.get("conversation")
    history = conversation.get("evidence_history") if isinstance(conversation, dict) else None
    entries = []
    relative = False
    for item in history if isinstance(history, list) else ():
        metadata = item.get("metadata") if isinstance(item, dict) else None
        if not isinstance(metadata, dict) or not (reference := metadata.get("calendar_reference")):
            continue
        field = item.get("field")
        if field == TARDINESS_FIELD:
            binding = metadata.get("tardiness")
            relative |= bool(binding and binding.get("month_source"))
        elif field in _HISTORICAL_FIELDS:
            binding = metadata.get("history")
            relative |= bool(binding and binding.get("month_sources"))
        else:
            continue
        entries.append({key: item[key] for key in _SOURCE_FIELDS} | {"calendar_reference": reference, "binding": binding})
    # Absolute-only sources continue to use the existing signed record format.
    return {"authority": "NONE", "entries": entries} if relative else None


def check_calendar_sources(audit, tardiness_history):
    anchored = {item["id"] for item in tardiness_history if item["binding"].get("month_source")}
    if audit is None:
        if anchored:
            raise ValueError("A retained relative observation requires its signed calendar evidence")
        return
    if (not isinstance(audit, dict) or set(audit) != {"authority", "entries"} or audit["authority"] != "NONE"
            or not isinstance(audit["entries"], list) or not 1 <= len(audit["entries"]) <= MAX_CLAIMS):
        raise ValueError("Invalid signed calendar audit")
    tardiness = {item["id"]: item for item in tardiness_history}
    seen = set()
    dates = {}
    relative = False
    for raw in audit["entries"]:
        item = CalendarEvidence.model_validate(raw)
        previous = dates.setdefault(item.source_revision, item.calendar_reference.day)
        if item.id in seen or item.calendar_reference.day != previous or item.model_dump(mode="json") != raw:
            raise ValueError("Inconsistent signed calendar evidence")
        if item.field == TARDINESS_FIELD:
            corresponding = tardiness.get(item.id)
            if not corresponding or any(corresponding[key] != raw[key] for key in (*_SOURCE_FIELDS[2:], "binding")):
                raise ValueError("Calendar evidence does not match the retained observation")
            relative |= bool(item.binding.month_source)
        else:
            relative |= bool(item.binding.month_sources)
        seen.add(item.id)
    if not anchored <= seen:
        raise ValueError("A retained relative observation requires its signed calendar evidence")
    if not relative:
        raise ValueError("A signed calendar audit requires an anchored relative month")
