"""Source-grounded Chinese decision readings for an explicitly enabled candidate."""
from dataclasses import dataclass
from hashlib import sha256
import hmac
import json
from math import isfinite
from pathlib import Path
import re
from unicodedata import normalize

from .decision_language import _DIGIT_CHARS, _lexical_candidates, _parts
from .decision_learned_language import LABELS, MAX_INPUT_BYTES, MAX_MODEL_BYTES, SCHEMA as V13_SCHEMA
from .decision_parser_registry import ParserSpec
from .decision_quantities import RANGE_CONNECTOR, quantity_edges, quantity_expression
from .decision_semantics import source_anchor

SCHEMA = "decision-structured-zh-v1"
SCOPES = ("direct", "conditional", "reported", "estimated", "hypothetical", "question", "unknown")
NONASSERTIVE = {"reported", "estimated", "hypothetical", "question", "unknown"}
HARD = LABELS[2:6]
FACTORS = {
    "none": ("none", "none", "none"),
    "measurement": ("fact", "none", "none"),
    "upper_inclusive": ("hard", "upper", "inclusive"),
    "upper_strict": ("hard", "upper", "strict"),
    "lower_inclusive": ("hard", "lower", "inclusive"),
    "lower_strict": ("hard", "lower", "strict"),
    "preference": ("soft", "none", "none"),
    "revision": ("edit", "none", "none"),
}
HEADS = (LABELS, *(tuple(dict.fromkeys(fields)) for fields in zip(*FACTORS.values())), SCOPES)
_OPS = {
    "low": "低于|少于|小于|未满|不到|不足|低过|少过|小过|短于|轻于|低於|少於|小於|<|＜",
    "high": "高于|超过|多于|大于|超出|高过|贵过|长于|重于|比.{1,6}还多|高於|超過|大於|>|＞",
    "floor": "不低于|不少于|不小于|不能低于|不能少于|不得低于|不能少过|至少|最少|最低|下限|最起码|起码|≥|>=|不低於",
    "ceiling": "不超过|不高于|不能高于|不得超过|不能超过|不能高过|至多|最多|最高|上限|封顶|顶多|≤|<=|不超過",
    "equal": "恰好|实测|實測|达到|达成|取|等于|为|是|有|到|為|達到|等於",
    "reject_equal": "不能达到|不可达到|不得达到|不能到|不得到|不能有",
}
# Leftmost matching favors maximal phrases, such as 不能低于 over 低于.
_OPERATOR = re.compile("|".join(f"(?P<{role}>{words})" for role, words in reversed(tuple(_OPS.items()))))
_SOFT = re.compile("希望|偏好|想要|尽量|盡量|最好|理想|更中意|最想|能有.+(?:更好|更合适|挺好)")
_HARD_MODAL = re.compile("必须|務必|务必|非得|一定得|得|不能|不可|不许|不得|需要")
_EDIT = re.compile("改成|改为|改為|更正|修正|换成|替换|調整到|调整到|更新为|以更新后|重新定在|重新定为")
_CONDITION = re.compile(r"^(?:如果|要是|若|倘若|假如|万一|萬一|只要|只在|除非|当|當)")
_PREFACE = re.compile(r"^(?:我(?:们|們)?(?:希望|要求|想要|觉得)?|(?:实际上|经核对|实测|目前|实际)|(?:只看|至于|就))\s*")
_TEMPORAL = re.compile(r"^(?:从.+?(?:起|开始|開始)|截至.+?(?:前|止)|今年|下个?月|下周|明年|本月|每周|每月)\s*")
_POSSESSIVE = re.compile(r"(?P<subject>[^的，,。！？：:；;《》「」“”]{1,28})的(?P<metric>[^的，,。！？：:；;]{1,24})")
_QUOTED_POSSESSIVE = re.compile(r"「(?P<subject>[^」]{1,28})」的「(?P<metric>[^」]{1,24})」")
_REF = re.compile(r"^(?:前者|后者|後者|那个|那個|这个|這個|它|其)")
_REPORT = re.compile(r"(?P<source>[^，,。！？：:；;「」“”]{1,24}?)(?:转述|表示|说|稱|称|告诉我|告訴我|说过|傳聞|传闻)")
_UNKNOWN = re.compile("不能确定|无法确定|不确定|说不准|說不準|未核对|不清楚|不知道|待确认|尚无|尚未|未定|真假")
_ESTIMATE = re.compile("预计|预测|估计|估算|估摸|大概|大约|可能|或许|预估|大約|預計|估計")
_HYPOTHESIS = re.compile("假设|假設|假定|假装|假裝|假想")
_REJECT = re.compile(r"^(?:就|便)?(?:不考虑|不接受|不同意|不要|不去|不行|不收|不做|不选|免谈|拒绝|不合格)")
_REJECT_BOUND = re.compile(r"^(?P<edge>及以上|及以下)(?:的[^，。]{0,24})?(?:都)?(?:不行|不收|不要|不考虑|不接受)$")
_RELATIVE = re.compile(r"^(?:还|還|更)(?P<edge>高|低|贵|貴|便宜|大|小|长|長|短|重|轻|輕)$")
_POSTFIX_BOUND = re.compile(r"^(?:就是|是|为|作|作为)?[^，。]{0,20}?(?P<edge>封顶|上限|下限)(?:为准)?$")
_NEGATED_OPERATOR = re.compile(r"(?:不能|不得|不可|不许|不可以|不應|不应)\s*$")
_JOIN = re.compile(r"(?:并且|並且|而且|另外|同时|同時|以及|且|而|但(?:是)?)")
_SEPARATORS = "。！？!?；;\n"
_EDGE_QUOTES = ' “「『"”」』：:'
_TRIM_MODAL = re.compile(r"(?:必须|务必|需要|不能|不可|不得|应当|非得|得|至少|将|預計|预计|估计|不会|会)+$")


def _anchor(text, start, end):
    return {"source": text[start:end], "start": start, "end": end}


def _scope(source, following, guard):
    if following in {"?", "？"} or re.search("吗[？?]?$|会不会|會不會|是不是|问过|問過|问道|問道", source):
        return "question"
    if re.search("并非不能|並非不能|不是不能|不表示必须|不能说必须", source) or _UNKNOWN.search(source):
        return "unknown"
    if _REPORT.search(source):
        return "reported"
    if _HYPOTHESIS.search(source):
        return "hypothetical"
    if _ESTIMATE.search(source):
        return "estimated"
    return "conditional" if guard or _CONDITION.match(source) else "direct"


def _cue(source, body, right, operator, suffix):
    if _EDIT.search(body):
        return "revision"
    if _SOFT.search(source):
        return "preference"
    if suffix:
        return {"及以上": "upper_strict", "及以下": "lower_strict", "封顶": "upper_inclusive",
                "上限": "upper_inclusive", "下限": "lower_inclusive"}[suffix["edge"]]
    if body.rstrip().endswith("比") and (relative := _RELATIVE.fullmatch(right)):
        return "lower_strict" if relative["edge"] in "高贵貴大长長重" else "upper_strict"
    word = operator.lastgroup if operator else ""
    denied = bool(operator and _NEGATED_OPERATOR.search(body[:operator.start()]))
    if word == "low":
        return "lower_inclusive" if denied or _REJECT.match(right) else "upper_strict"
    if word == "high":
        return "upper_inclusive" if denied or _REJECT.match(right) else "lower_strict"
    if word == "floor":
        return "lower_inclusive"
    if word == "ceiling":
        return "upper_inclusive"
    if word == "reject_equal":
        return "upper_strict"
    if word == "equal":
        return "lower_inclusive" if re.search("必须|务必|至少|至少得", body) else "measurement"
    return None


@dataclass(frozen=True)
class Frame:
    source: str
    start: int
    parts: dict
    quantity: dict
    scope: str
    cue: str | None
    following: str

    def keys(self, *, structured=True):
        q = self.parts["quantity"]
        first, last = q["start"] - self.start, q["end"] - self.start
        left = normalize("NFKC", self.source[:first]).casefold()
        right = normalize("NFKC", self.source[last:]).casefold()
        word = "".join(("^" + left[-48:] + "◇" + right[:48] + "$" + self.following).split())
        keys = {"bias", "shape:" + self.quantity["kind"]}
        for size in (1, 2, 3):
            keys.update(f"{size}:{word[i:i + size]}" for i in range(len(word) - size + 1))
        if structured:
            keys.update((f"cue:{self.cue}", f"scope:{self.scope}", f"unit:{bool(self.quantity['unit'])}"))
            keys.update("role:" + role for role in self.parts)
        return tuple(sorted(keys))

    def candidate(self, label, scope):
        result = {"source": self.source, "start": self.start, "end": self.start + len(self.source),
                  "kind": label, "parts": self.parts, "reading": scope}
        if bounds := self.quantity.get("rational_bounds"):
            result["exact_quantity"] = {"unit": self.quantity["unit"],
                                        "bounds": {side: list(map(str, value)) for side, value in bounds.items()}}
        return result


def _frame(text, start, end, quantity, guard, following, speaker=None, uncertain=False):
    source = text[start:end]
    span = quantity["anchor"]["span"]
    lo, hi = span["start"], span["end"]
    left, right = text[start:lo], text[hi:end].strip(_EDGE_QUOTES)
    parts = {"quantity": _anchor(text, lo, hi)}
    if guard:
        parts["guard"] = guard
    if speaker:
        parts["speaker"] = speaker
    scope = _scope(source, following, guard)
    if scope in {"direct", "conditional"}:
        scope = "reported" if speaker else "unknown" if uncertain else scope
    body = left.lstrip(' “『"”」』：:')
    body_start = start + len(left) - len(body)
    if report := _REPORT.match(body):
        parts["speaker"] = _anchor(text, body_start + report.start("source"), body_start + report.end("source"))
        body = body[report.end():].lstrip(_EDGE_QUOTES)
        body_start = lo - len(body)
    if join := re.match(r"^(?:同时|同時|另外|而且|并且|並且|但是)\s*", body):
        body_start += join.end()
        body = body[join.end():]
    if period := _TEMPORAL.match(body):
        parts["time"] = _anchor(text, body_start, body_start + len(period[0].rstrip()))
        body = body[period.end():]
        body_start += period.end()
    operators = list(_OPERATOR.finditer(body))
    operator = operators[-1] if operators else None
    if (len(operators) > 1 and operator[0] in {"是", "为", "為", "有", "到", "达到"}
            and operators[-2].lastgroup in {"floor", "ceiling"}
            and not body[operators[-2].end():operator.start()].strip(" 得要只也可")):
        operator = operators[-2]
    suffix = _REJECT_BOUND.fullmatch(right) or _POSTFIX_BOUND.fullmatch(right)
    edit = _EDIT.search(body)
    if edit:
        parts["revision_marker"] = _anchor(text, body_start + edit.start(), body_start + edit.end())
    if suffix:
        right_start = text.index(right, hi, end)
        parts["operator"] = _anchor(text, right_start + suffix.start("edge"), right_start + suffix.end("edge"))
    elif body.rstrip().endswith("比") and _RELATIVE.fullmatch(right):
        edge = body_start + len(body.rstrip())
        parts["operator"] = _anchor(text, edge - 1, edge)
    elif operator:
        parts["operator"] = _anchor(text, body_start + operator.start(), body_start + operator.end())
    modal = _SOFT.search(body) or _HARD_MODAL.search(body)
    if modal:
        parts["modal"] = _anchor(text, body_start + modal.start(), body_start + modal.end())
    if negation := re.search(r"不能|不可|不得|不(?=超过|低于|高于|少于|小于)|未满", body):
        parts["negation"] = _anchor(text, body_start + negation.start(), body_start + negation.end())
    elif rejection := _REJECT.match(right):
        index = text.index(right, hi, end)
        parts["negation"] = _anchor(text, index, index + rejection.end())
    stops = [item.start() for item in (operator, edit) if item]
    if "operator" in parts and parts["operator"]["start"] < lo:
        stops.append(parts["operator"]["start"] - body_start)
    mention = body[:min(stops, default=len(body))].strip()
    base = body_start + len(body) - len(body.lstrip())
    if preface := _PREFACE.match(mention):
        mention = mention[preface.end():]
        base += preface.end()
    if mention.startswith("把"):
        mention = mention[1:]
        base += 1
    mention = _TRIM_MODAL.sub("", mention).rstrip()
    quoted = _QUOTED_POSSESSIVE.fullmatch(mention)
    mention = mention if quoted else mention.rstrip(_EDGE_QUOTES)
    if match := quoted or _POSSESSIVE.fullmatch(mention):
        for role in ("subject", "metric"):
            key = "reference" if role == "subject" and _REF.fullmatch(match[role]) else role
            parts[key] = _anchor(text, base + match.start(role), base + match.end(role))
    elif mention and re.fullmatch(r"[\w· -]{1,24}", mention):
        role = "reference" if _REF.fullmatch(mention) else "metric"
        parts[role] = _anchor(text, base, base + len(mention))
    if not mention and suffix and suffix["edge"] in {"及以上", "及以下"}:
        if after := re.match(r"的(?P<metric>.+?)(?:都)?(?:不行|不收|不要|不考虑|不接受)$", right[suffix.end("edge"):]):
            index = text.index(right, hi, end) + suffix.end("edge")
            parts["metric"] = _anchor(text, index + after.start("metric"), index + after.end("metric"))
    if edit and ("subject" in parts or "reference" in parts or "metric" in parts):
        target = [parts[r] for r in ("subject", "reference", "metric") if r in parts]
        parts["revision_target"] = _anchor(text, target[0]["start"], target[-1]["end"])
    cue = _cue(source, body, right, operator, suffix)
    if (scope == "direct" and "subject" in parts and operator and operator.lastgroup in {"low", "high"}
            and not modal and not _REJECT.match(right) and "才" not in right):
        cue = "measurement"
    return Frame(source, start, parts, quantity, scope, cue, following)


def _closing_bound_digit(source):
    """A final digit can compete as a scalar when an adjacent comparison governs it."""
    body = source.rstrip()
    if len(body) < 2 or body[-1] not in _DIGIT_CHARS:
        return None
    prefix = body[:-1].rstrip()
    operators = list(_OPERATOR.finditer(prefix))
    if operators and operators[-1].end() == len(prefix) and operators[-1].lastgroup in {"floor", "ceiling", "low", "high"}:
        return len(body) - 1
    return None


def _number_groups(source, digest, *, qualify_unit_tails=False, extended_dimensions=False, complete_quantity_frames=False,
                   contextual_single_scalar=False):
    bound_digit_at = _closing_bound_digit(source) if contextual_single_scalar else None
    numbers = [n for n in _lexical_candidates(source, digest, compose=True, qualify_unit_tails=qualify_unit_tails,
                                            extended_dimensions=extended_dimensions,
                                            complete_quantity_frames=complete_quantity_frames, bound_digit_at=bound_digit_at)
               if n["kind"] == "quantity"]
    groups = []
    for number in numbers:
        first, _ = quantity_edges(number)
        if groups:
            _, last = quantity_edges(groups[-1][-1])
            gap = source[last:first]
            if not gap.strip() or re.fullmatch(RANGE_CONNECTOR, gap):
                groups[-1].append(number)
                continue
        groups.append([number])
    return groups


def hypotheses(text: str, *, qualify_unit_tails=False, extended_dimensions=False, complete_quantity_frames=False,
               contextual_single_scalar=False) -> list[Frame]:
    """Generate open anchored readings using lexical quantities and clause structure."""
    if len(text.encode("utf-8")) > MAX_INPUT_BYTES:
        return []
    digest = sha256(text.encode()).hexdigest()
    output = []
    for sentence, offset in _parts(text, _SEPARATORS):
        following = text[offset + len(sentence):].lstrip()[:1]
        clauses = list(_parts(sentence, ",，"))
        guard = speaker = None
        uncertain = False
        if len(clauses) > 1:
            first, first_pos = clauses[0]
            last, last_pos = clauses[-1]
            if reported := _REPORT.fullmatch(first):
                speaker = _anchor(text, offset + first_pos, offset + first_pos + reported.end("source"))
                clauses = clauses[1:]
            if _CONDITION.match(first):
                guard = _anchor(text, offset + first_pos, offset + first_pos + len(first))
                clauses = clauses[1:]
            if last.startswith(("除非", "但如果", "但若", "但要是")):
                uncertain = guard is not None
                guard = _anchor(text, offset + last_pos, offset + last_pos + len(last))
                clauses = clauses[:-1]
            if uncertain or guard and len(guard["source"]) > 400:
                guard, uncertain = None, True
        for clause, relative in clauses:
            base = offset + relative
            if guard and (clause.startswith(("否则", "不然", "只有")) or _CONDITION.match(clause)):
                guard, uncertain = None, True
            groups = _number_groups(clause, digest, qualify_unit_tails=qualify_unit_tails,
                                    extended_dimensions=extended_dimensions, complete_quantity_frames=complete_quantity_frames,
                                    contextual_single_scalar=contextual_single_scalar)
            cuts = [0]
            for left, right in zip(groups, groups[1:]):
                end, start = quantity_edges(left[-1])[1], quantity_edges(right[0])[0]
                separators = list(_JOIN.finditer(clause, end, start))
                cuts.append(separators[-1].end() if separators else end)
            cuts.append(len(clause))
            for first, last, group in zip(cuts, cuts[1:], groups):
                if last - first > 400:
                    continue
                # Compose using clause-relative coordinates, then promote to turn offsets.
                quantity = quantity_expression(clause[first:last], first, group, digest, retain_rational=complete_quantity_frames)
                unknown_tail = any(number["reading"] == "UNQUALIFIED_UNIT_TAIL" for number in group)
                if not quantity and unknown_tail:
                    first_edge, last_edge = quantity_edges(group[0])[0], quantity_edges(group[-1])[1]
                    quantity = {"kind": "unqualified_tail", "unit": None, "period": None, "lower": None, "upper": None,
                                "anchor": source_anchor(clause[first_edge:last_edge], first_edge, digest)}
                if not quantity:
                    [number] = group if len(group) == 1 else [None]
                    if (number is None or number["reading"] != "LITERAL" or number["value"] is None
                            or number["unit"] or re.search(r"[-−﹣－+＋负正]\s*$", clause[first:number["span"]["start"]])):
                        continue
                    span = number["span"]
                    quantity = {"kind": "untyped", "unit": None, "period": None, "lower": number["value"],
                                "upper": number["value"], "anchor": source_anchor(number["source"], span["start"], digest)}
                anchor = quantity["anchor"]
                span = anchor["span"]
                anchor["span"] = {"start": base + span["start"], "end": base + span["end"]}
                if scope := quantity.get("period_scope"):
                    for role in ("anchor", "count_anchor"):
                        if role in scope:
                            span = scope[role]["span"]
                            scope[role]["span"] = {"start": base + span["start"], "end": base + span["end"]}
                output.append(_frame(text, base + first, base + last, quantity, guard, following, speaker,
                                     uncertain or unknown_tail))
                if len(output) > 96:
                    return []
    return output


def _scores(weights, keys, labels):
    scores = dict.fromkeys(labels, 0.0)
    for key in keys:
        for label, value in weights.get(key, {}).items():
            scores[label] += value
    return scores


@dataclass(frozen=True)
class StructuredModel:
    weights: tuple
    digest: str

    def rank(self, frame, *, mode="hybrid"):
        keys = frame.keys()
        scores = [_scores(head, keys, labels) for head, labels in zip(self.weights, HEADS)]
        scope = max(SCOPES, key=scores[-1].__getitem__)
        factor = {label: sum(score[value] for score, value in zip(scores[1:4], fields))
                  for label, fields in FACTORS.items()}
        merit = (factor if mode == "factor" else scores[0] if mode == "joint" else
                 {label: scores[0][label] + 0.25 * factor[label] for label in LABELS})
        ranked = sorted(LABELS, key=lambda label: -merit[label])
        if mode == "hybrid":
            scope = frame.scope if frame.scope != "direct" else scope
            if scope in NONASSERTIVE:
                ranked = ["none", *(label for label in ranked if label not in HARD and label != "none")]
            elif frame.cue:
                ranked.remove(frame.cue)
                ranked.insert(0, frame.cue)
        return ranked, scope

    def parse(self, raw):
        return structured_candidates(raw.text, self)


def structured_candidates(text, model):
    result = []
    for frame in hypotheses(text):
        if model is None:
            label = "none" if frame.scope in NONASSERTIVE else frame.cue or "none"
            scope = frame.scope
        else:
            ranked, scope = model.rank(frame)
            label = ranked[0]
        # Preserve uncertain readings in the structured output with no hard label.
        if label != "none" or scope in NONASSERTIVE:
            result.append(frame.candidate(label, scope))
    return result


def register_structured(registry, model):
    source = "sha256:" + model.digest if model else __name__
    spec = ParserSpec("structured_zh", "0.14.0", source,
                      ("open_frame_proposals", "scoped_quantity_relations"), MAX_INPUT_BYTES)
    registry.register(spec, model.parse if model else lambda raw: structured_candidates(raw.text, None))
    registry.enable(spec.key)


def model_document(weights, training_sha256):
    return (json.dumps({"schema": SCHEMA, "weights": weights, "train_sha256": training_sha256},
                       ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def _verified_model_bytes(path, expected_sha256):
    with Path(path).open("rb") as file:
        data = file.read(MAX_MODEL_BYTES + 1)
    digest = sha256(data).hexdigest()
    if len(data) > MAX_MODEL_BYTES or not hmac.compare_digest(digest, expected_sha256):
        raise ValueError("Candidate model size or digest mismatch")
    return data, digest


def load_candidate(path, expected_sha256):
    data, digest = _verified_model_bytes(path, expected_sha256)
    payload = json.loads(data)
    from .decision_sequence_fusion import SCHEMAS as FUSION_SCHEMAS, load_fusion
    from .decision_sequence_language import SCHEMA as SEQUENCE_SCHEMA, load_sequence

    schema = payload.get("schema") if isinstance(payload, dict) else None
    if schema in FUSION_SCHEMAS:
        return load_fusion(path, payload, digest)
    if schema == SEQUENCE_SCHEMA:
        return load_sequence(data, digest)
    if schema == V13_SCHEMA:
        from .decision_learned_language import load_model
        return load_model(path, expected_sha256)
    return _load_structured(payload, digest)


def _load_structured(payload, digest):
    if (not isinstance(payload, dict) or set(payload) != {"schema", "weights", "train_sha256"}
            or payload["schema"] != SCHEMA or not isinstance(payload["train_sha256"], str)
            or not re.fullmatch("[a-f0-9]{64}", payload["train_sha256"])):
        raise ValueError("Unsupported structured candidate model")
    weights = payload["weights"]
    if not isinstance(weights, list) or len(weights) != len(HEADS):
        raise ValueError("Invalid structured heads")
    for head, labels in zip(weights, HEADS):
        if not isinstance(head, dict):
            raise ValueError("Invalid structured head")
        for key, row in head.items():
            if (not 1 <= len(key) <= 48 or not isinstance(row, dict) or not row or not set(row) <= set(labels)
                    or any(type(w) not in (float, int) or abs(w) > 1000 or not isfinite(w) for w in row.values())):
                raise ValueError("Invalid structured weights")
    return StructuredModel(tuple(weights), digest)


def main():
    import argparse
    import sys

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    args = parser.parse_args()
    try:
        model = load_candidate(args.model, args.sha256)
        if not isinstance(model, StructuredModel):
            raise ValueError("Expected a v0.14 candidate")
        text = sys.stdin.buffer.read(MAX_INPUT_BYTES + 1).decode()
        if len(text.encode()) > MAX_INPUT_BYTES:
            raise ValueError("Candidate input exceeds the local byte limit")
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps({"admission": "NOT_ADMITTED", "authority": "NONE", "artifact_sha256": model.digest,
                      "candidates": structured_candidates(text, model)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
