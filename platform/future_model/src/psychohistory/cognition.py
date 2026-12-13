"""Clause chart for explicit, single-horizon hypothetical resource questions."""
from dataclasses import dataclass
from collections import defaultdict
import re

from . import decision_query as q


@dataclass(frozen=True)
class Reading:
    period: str
    anchor: q.Source
    clauses: tuple
    edges: int


def attribute_joins(cells, *, inverse=False):
    """Index adjacent chart cells once. Yield span, predicate and typed argument."""
    by_start = defaultdict(list)
    for (start,end),items in cells.items():
        for item in items:
            by_start[start].append((end,item))
    for start, left_edges in by_start.items():
        for middle, left in left_edges:
            for end,right in by_start.get(middle,()):
                predicate,amount = left,right
                if inverse and left[0] == 'amount':
                    predicate,amount = right,left
                if (predicate[0] == 'predicate' and amount[0] == 'amount'
                        and predicate[1] in ('*',amount[1])):
                    yield start,end,predicate,amount


def chart(source, names, proposals):
    """Bottom-up span joins. A model lattice restricts quantity and modal edges."""
    s = source.text
    cells = defaultdict(set)
    lexicon = {name: ('entity', name) for name in names}
    predicates = {**q.COST_WORDS, '耗时': '耗时', '用时': '耗时', '费用': '费用',
                  '需要': '*', '需': '*', '占用': '*'}
    for word, role in predicates.items():
        for match in re.finditer(word, s):
            if proposals is not None and role == '*' and match.span() not in proposals['modal']:
                continue
            cells[match.span()].add(('predicate', role))
    for word, item in lexicon.items():
        if s.startswith(word):
            cells[0, len(word)].add(item)
    for match in re.finditer(q.AMOUNT, s):
        if proposals is not None and match.span() not in proposals['quantity']:
            continue
        unit = q.UNITS[match['unit']][0]
        dimension = '费用' if unit in q.MONEY else '耗时' if unit == 'minute' else None
        if dimension:
            cells[match.span()].add(('amount', dimension, match[0]))
    for left,end,_,amount in attribute_joins(cells):
        cells[left,end].add(('attribute', amount[1], amount[2]))
    return {a[1] + b[1] + b[2] for (start, mid), items in cells.items() if start == 0
            for a in items if a[0] == 'entity'
            for b in cells.get((mid, len(s)), ()) if b[0] == 'attribute'}


def compose(raw, hybrid=False):
    if len(raw.text.encode()) > q.MAX_BYTES or q.INTRO.match(raw.text):
        return None
    parts = list(q._scope(raw))
    if not 3 <= len(parts) <= q.MAX_CLAUSES:
        return None
    anchor = goal = None
    pending, limits = [], []
    for source in parts:
        text = source.text
        if raw.text[source.end:].lstrip().startswith(('?', '？')) and not q.QUERY.fullmatch(q._surface(text)):
            return None
        period, tail = q._opening(text)
        if period:
            if anchor:
                return None
            anchor = (period, source)
            if not tail:
                continue
            source = q.Source(raw, source.end-len(tail), source.end)
            text = tail
        surface = q._surface(text)
        if match := q.QUERY.fullmatch(surface):
            if goal:
                return None
            goal = (source, surface)
            names = re.split('[与和、]', match['names'])
            if len(set(names)) != len(names) or any(not n or re.search(
                    '假设|如果|没有|并非|据说|可能|不|说|预计|其实|[0-9]', n) for n in names):
                return None
        elif q.BOUND.fullmatch(surface):
            limits.append((source, surface))
        else:
            pending.append(source)
    if not (goal and anchor and limits and pending):
        return None
    if q.original_entry(raw.text) and all(q.VALUE.fullmatch(q._surface(s.text)) for s in pending):
        # Existing fully recognized openings keep their versioned audit bytes.
        return None
    frames = []
    if hybrid:
        [batch] = q._model()[1].propose(raw)
        frames = batch['candidates']
    values = []
    edges = 0
    for source in pending:
        lattice = defaultdict(set) if hybrid else None
        for frame in frames:
            for role, part in frame.get('parts', {}).items():
                span = part['span']
                if source.start <= span['start'] < span['end'] <= source.end:
                    lattice[role].add((span['start']-source.start, span['end']-source.start))
                    edges += 1
        paths = chart(source, names, lattice)
        if len(paths) != 1:
            return None
        values.append((source, paths.pop()))
    return Reading(*anchor, tuple(limits + values + [goal]), edges)


def search(turns):
    """Frozen-model ablation, never used to authorize or persist a result."""
    if q.original_entry(turns[0].text) and compose(turns[0]) is None:
        return q.replay(turns, revision=len(turns))
    reading = compose(turns[0], True)
    if reading is None:
        return {}
    return q.replay(turns, revision=len(turns), hybrid=True)


def align(text, tracked):
    """Resolve mentions only inside the current, independently checked schedule."""
    names = defaultdict(set)
    for task in tracked.request.tasks:
        names[task.id].add(task.id)
    for dep in tracked.funding_dependencies:
        for task in dep.task_scopes():
            for name in (dep.payment, task.task_label):
                if name:
                    names[name].add(task.task_id)
    for key, name in tracked.proposal.get('task_labels', {}).items():
        names[name].add(key)
    mentions = text.split('、')
    candidates = [sorted(names.get(name, ())) for name in mentions]
    return dict(mentions=mentions, candidates=candidates, scope='current_schedule',
                parent=tracked.latest['dependency_sha256'], authority='NONE')


def tracked_trial(text, tracked):
    """An explicit ID list requests a whole-plan trial, never a ledger edit."""
    body, separator, amount = text.partition('，假设另有支出')
    if not separator:
        return None
    identity = align(body, tracked)
    ids = [task.id for task in tracked.request.tasks]
    confirmed = all(options == [name] and name in ids
                    for name, options in zip(identity['mentions'], identity['candidates']))
    if not confirmed or len(set(identity['mentions'])) != len(identity['mentions']):
        return identity, None
    identity['tasks'] = [task.model_dump(mode='json') for task in tracked.request.tasks
                         if task.id in identity['mentions']]
    return identity, '假设另有支出' + amount
