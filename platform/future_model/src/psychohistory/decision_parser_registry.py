"""Reviewed local parsers can emit source-grounded alternatives for inspection."""

from collections.abc import Callable
from dataclasses import asdict, dataclass
from hashlib import sha256
import re
from fractions import Fraction
from threading import RLock


@dataclass(frozen=True)
class RawTurn:
    text: str
    session_instance: str
    revision: int
    turn_index: int
    authority_generation: int

    def describe(self):
        return {"contract": "1.0.0", "raw_sha256": sha256(self.text.encode("utf-8")).hexdigest(),
                "encoding": "unicode_code_points", "session_instance": self.session_instance,
                "turn_index": self.turn_index, "revision": self.revision,
                "authority_generation": self.authority_generation}


@dataclass(frozen=True)
class ParserSpec:
    name: str
    version: str
    source: str
    capabilities: tuple[str, ...]
    maximum_input_bytes: int = 12000

    @property
    def key(self):
        return f"{self.name}@{self.version}"


class ParserRegistry:
    """Accept only explicit, reviewed in-process registrations during assembly.

    Application callers cannot register modules. The host projects actionable
    claims using its own parser and shows these outputs as provisional candidates.
    """

    def __init__(self):
        self._lock = RLock()
        self._known: dict[str, tuple[ParserSpec, Callable]] = {}
        self._enabled: dict[str, None] = {}

    def register(self, spec: ParserSpec, parse: Callable[[RawTurn], list[dict]]):
        if (not re.fullmatch(r"[a-z][a-z0-9_]{1,63}@[0-9]+\.[0-9]+\.[0-9]+", spec.key)
                or not spec.source.strip() or not spec.capabilities or not callable(parse)
                or not 1 <= spec.maximum_input_bytes <= 16000):
            raise ValueError("Invalid local parser contract")
        with self._lock:
            if spec.key in self._known or len(self._known) >= 8:
                raise ValueError("Duplicate parser version or registry full")
            self._known[spec.key] = (spec, parse)

    def enable(self, key):
        with self._lock:
            if key not in self._known:
                raise ValueError("Unknown parser version")
            self._enabled[key] = None

    def disable(self, key):
        with self._lock:
            self._enabled.pop(key, None)

    def describe(self):
        with self._lock:
            return [{**asdict(spec), "key": key, "enabled": key in self._enabled,
                     "permission": "LOCAL_SOURCE_ONLY", "authority": "NONE"}
                    for key, (spec, _) in self._known.items()]

    def propose(self, raw: RawTurn):
        with self._lock:
            entries = [self._known[key] for key in self._enabled]
        output = []
        for spec, parse in entries:
            candidates = []
            status = "NEEDS_CONFIRMATION"
            if len(raw.text.encode("utf-8")) > spec.maximum_input_bytes:
                status = "INPUT_LIMIT"
            else:
                try:
                    candidates = _ground(raw.text, parse(raw), closed_scalar="closed_unit_sources" in spec.capabilities)
                except ValueError:
                    status = "INVALID_OUTPUT"
                except Exception:
                    status = "PARSER_FAILED"
            output.append({"key": spec.key, "status": status, "authority": "NONE",
                           "candidates": candidates})
        return output


def compositional_registry():
    """Assemble the reviewed candidate for explicit native-host opt-in."""
    registry = ParserRegistry()
    register_compositional_candidate(registry)
    return registry


def register_compositional_candidate(registry: ParserRegistry):
    """Enable the candidate on a host that already assembles a registry."""
    from .decision_language_candidate import SPEC, parse

    registry.register(SPEC, parse)
    registry.enable(SPEC.key)


_PART_ROLES = {"subject", "owner", "metric", "modal", "operator", "quantity", "guard", "conjunction",
               "speaker", "time", "reference", "negation", "revision_marker", "revision_target", "postfix_operator", "topic",
               "unit", "unit_declaration", "period", "source_document"}
_READINGS = {"direct", "conditional", "reported", "estimated", "hypothetical", "question", "unknown"}
_ANCHOR_FIELDS = {"source", "start", "end"}


def _anchor(text, item):
    start, end = item["start"], item["end"]
    source = item["source"]
    if (type(start) is not int or type(end) is not int or not 0 <= start < end <= len(text)
            or not 1 <= end - start <= 400 or not isinstance(source, str) or text[start:end] != source):
        raise ValueError("Invalid source anchor")
    return {"source": source, "span": {"start": start, "end": end}}


def _exact_quantity(item):
    if not isinstance(item, dict) or set(item) != {"unit", "bounds"} or item["unit"] != "minute":
        raise ValueError("Invalid exact quantity unit")
    bounds = item["bounds"]
    if not isinstance(bounds, dict) or set(bounds) != {"lower", "upper"}:
        raise ValueError("Invalid exact quantity bounds")
    fractions = []
    for side in ("lower", "upper"):
        pair = bounds[side]
        if (not isinstance(pair, list) or len(pair) != 2 or not all(isinstance(value, str)
                and re.fullmatch(r"(?:0|[1-9][0-9]{0,31})", value) for value in pair) or pair[1] == "0"):
            raise ValueError("Invalid exact quantity coefficient")
        numerator, denominator = map(int, pair)
        fraction = Fraction(numerator, denominator)
        if fraction.denominator != denominator:
            raise ValueError("Exact quantity coefficients must be reduced")
        fractions.append(fraction)
    if fractions[0] > fractions[1]:
        raise ValueError("Invalid exact quantity order")
    return {"unit": "minute", "bounds": {key: list(value) for key, value in bounds.items()}}


def _civil_time(item):
    if (not isinstance(item, dict) or set(item) != {"local_times", "calendar_resolution"}
            or item["calendar_resolution"] != "UNKNOWN"):
        raise ValueError("A civil clock must preserve unknown calendar resolution")
    readings = item["local_times"]
    if (not isinstance(readings, list) or not 1 <= len(readings) <= 2
            or any(not isinstance(value, str) or not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", value)
                   for value in readings)
            or len(readings) == 2 and (int(readings[1][:2]) - int(readings[0][:2]) != 12
                                      or readings[0][2:] != readings[1][2:])):
        raise ValueError("Invalid local clock readings")
    return {"local_times": list(readings), "calendar_resolution": "UNKNOWN"}


def _ground(text, items, *, closed_scalar=False):
    if not isinstance(items, list) or len(items) > 96:
        raise ValueError("Invalid candidates")
    checked = []
    required = _ANCHOR_FIELDS | {"kind"}
    for item in items:
        if (not isinstance(item, dict) or not required <= set(item) <= required | {
            "parts", "reading", "scopes", "exact_quantity", "civil_time", "qualified_quantity",
        }):
            raise ValueError("Invalid candidate fields")
        kind = item["kind"]
        if not isinstance(kind, str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,39}", kind):
            raise ValueError("Invalid candidate kind")
        candidate = {**_anchor(text, item), "kind": kind}
        if "reading" in item:
            if not isinstance(item["reading"], str) or item["reading"] not in _READINGS:
                raise ValueError("Invalid candidate reading")
            candidate["reading"] = item["reading"]
        if "parts" in item:
            parts = item["parts"]
            if not isinstance(parts, dict) or not parts or not set(parts) <= _PART_ROLES:
                raise ValueError("Invalid candidate parts")
            candidate["parts"] = {}
            for role, part in parts.items():
                if not isinstance(part, dict) or set(part) != _ANCHOR_FIELDS:
                    raise ValueError("Invalid part fields")
                anchor = _anchor(text, part)
                if role == "guard":
                    in_scope = part["end"] <= item["start"] or item["end"] <= part["start"]
                elif role == "conjunction":
                    in_scope = part["end"] <= item["start"]
                elif role == "speaker":
                    in_scope = part["end"] <= item["end"]
                else:
                    in_scope = item["start"] <= part["start"] < part["end"] <= item["end"]
                if not in_scope:
                    raise ValueError("Invalid part scope")
                candidate["parts"][role] = anchor
        if "scopes" in item:
            scopes = item["scopes"]
            if not isinstance(scopes, list) or len(scopes) > 6:
                raise ValueError("Invalid composed scopes")
            candidate["scopes"] = []
            seen = set()
            for scope in scopes:
                if not isinstance(scope, dict) or set(scope) != _ANCHOR_FIELDS | {"kind"}:
                    raise ValueError("Invalid scope fields")
                kind = scope["kind"]
                if (not isinstance(kind, str) or kind in seen
                        or kind not in {"guard", "speaker", "time", "uncertainty", "question", "hypothesis"}):
                    raise ValueError("Invalid scope kind")
                seen.add(kind)
                candidate["scopes"].append({"kind": kind, **_anchor(text, scope)})
        if "exact_quantity" in item:
            if "quantity" not in candidate.get("parts", {}):
                raise ValueError("An exact quantity requires its raw anchor")
            candidate["exact_quantity"] = _exact_quantity(item["exact_quantity"])
        if "civil_time" in item:
            if ("quantity" not in candidate.get("parts", {}) or "exact_quantity" in item
                    or candidate["kind"] not in {"none", "measurement", "revision"}):
                raise ValueError("A civil clock requires a raw anchor and descriptive event role")
            candidate["civil_time"] = _civil_time(item["civil_time"])
        if "qualified_quantity" in item:
            from .decision_clause_units import validate_clause_unit

            if "quantity" not in candidate.get("parts", {}) or "civil_time" in candidate or "exact_quantity" in candidate:
                raise ValueError("A qualified quantity must retain its distinct scalar source")
            candidate["qualified_quantity"] = validate_clause_unit(text, item, closed_scalar=closed_scalar)
        checked.append(candidate)
    return checked
