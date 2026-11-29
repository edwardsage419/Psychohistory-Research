"""Bounded compositional comparison candidate; no decision authority."""
from dataclasses import dataclass, asdict
from decimal import Decimal
from hashlib import sha256
import re
import unicodedata

METRICS = {
    '预算': ('cost', '元', 'yuan'),
    '月薪': ('income', '元', 'yuan/month'),
    '每周工时': ('hours', '小时', 'hours/week'),
    '每周到岗': ('onsite', '天', 'days/week'),
}
VERBS = {'超过': '>', '高于': '>', '低于': '<', '少于': '<',
         '大于': '>', '小于': '<', '至少': '>=', '最多': '<=',
         '大于等于': '>=', '小于等于': '<=', '>=': '>=', '<=': '<=', '>': '>', '<': '<'}
COMPLEMENT = {'>': '<=', '<': '>=', '>=': '<', '<=': '>'}
# Separate lexical roles; negation complements the predicate, modality does not.
PREFIX = {
    '': ('UNSPECIFIED', False), '不': ('UNSPECIFIED', True),
    '必须': ('HARD_CANDIDATE', False), '不得': ('HARD_CANDIDATE', True),
    '不能': ('HARD_CANDIDATE', True), '不准': ('HARD_CANDIDATE', True),
    '不要': ('DIRECTIVE', True), '别': ('DIRECTIVE', True),
    '不应': ('DIRECTIVE', True), '请勿': ('DIRECTIVE', True),
    '最好': ('PREFERENCE', False), '最好不要': ('PREFERENCE', True),
    '希望': ('PREFERENCE', False), '不希望': ('PREFERENCE', True),
    '不必': ('NO_REQUIREMENT', None), '无需': ('NO_REQUIREMENT', None),
    '不一定': ('UNKNOWN', None), '未必': ('UNKNOWN', None),
}
VERSION = 'bounded-polarity-candidate/1'

@dataclass(frozen=True)
class Candidate:
    raw_sha256: str
    metric: str
    unit: str
    threshold: str
    predicate: str
    negated: bool | None
    modality: str
    relation: str | None
    authority: str = 'NONE'


def number(token):
    # Bounded numeric grammar: exact decimal, or unambiguous integer Chinese
    # forms accepted by this small grammar. Colloquial omitted places unknown.
    if re.fullmatch(r'[0-9]+(?:\.[0-9]+)?', token) and len(token) <= 20:
        v = Decimal(token)
    else:
        digits = dict(zip('零〇一二两三四五六七八九', [0,0,1,2,2,3,4,5,6,7,8,9]))
        if token in digits:
            v = Decimal(digits[token])
        else:
            m = re.fullmatch(r'([一二两三四五六七八九])?(十|百|千|万)([一二三四五六七八九])?', token)
            if not m or (m[3] and m[2] != '十') or (not m[1] and m[2] != '十'):
                return None
            v = Decimal((digits[m[1]] if m[1] else 1)*{'十':10,'百':100,'千':1000,'万':10000}[m[2]] + (digits[m[3]] if m[3] else 0))
    if not 0 <= v <= 100_000_000_000 or v.as_tuple().exponent < -8:
        return None
    return format(v.normalize(), 'f')


def parse(raw):
    if type(raw) is not str or len(raw) > 400:
        return None
    s = unicodedata.normalize('NFKC', raw).strip().removesuffix('。')
    # Full consumption: no fallback substring extraction. No unsupported scope,
    # attribution, conjunction, nested modality, range, period or currency.
    results = set()
    for label, (metric, suffix, unit) in METRICS.items():
        if not s.startswith(label) or not s.endswith(suffix):
            continue
        body = s[len(label):-len(suffix)].strip()
        for prefix, (modality, negated) in PREFIX.items():
            if not body.startswith(prefix):
                continue
            tail = body[len(prefix):].strip()
            for verb, predicate in VERBS.items():
                if not tail.startswith(verb):
                    continue
                n = number(tail[len(verb):].strip())
                if n is None or (metric == 'onsite' and Decimal(n) > 7):
                    continue
                relation = None if negated is None else COMPLEMENT[predicate] if negated else predicate
                results.add(Candidate(sha256(raw.encode()).hexdigest(), metric, unit, n, predicate, negated, modality, relation))
    return next(iter(results)) if len(results) == 1 else None


def project(candidate, raw, confirmation, current_scope):
    """Research contract only: trusted host must supply a real explicit confirmation.
    No auto-admission. Scope identity is a fixture tuple, not a security token.
    """
    if candidate is None or candidate != parse(raw) or candidate.relation is None:
        return None
    if candidate.modality in {'UNKNOWN', 'NO_REQUIREMENT', 'PREFERENCE'}:
        return None
    expected = (VERSION, candidate, current_scope, 'HARD')
    if confirmation != expected:
        return None
    return (candidate.metric, candidate.unit, Decimal(candidate.threshold), candidate.relation)
