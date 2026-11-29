"""Research-only v0.15 fusion counterfactuals on existing author development sets."""
import re
from train_v15_sequence import (
    ROOT, PATHS, FIXED, FIXED_HASH, annotated, composed_metrics, corpus, evaluate,
    fixed_predictions, load_candidate, read_split, structure_metrics, tagged_spans,
)
from psychohistory.decision_parser_registry import _ground
from train_v14_language import semantic_signature
from psychohistory.decision_sequence_language import load_sequence, _quantity_span

data = (ROOT / 'models/v15_sequence_zh.json').read_bytes()
model = load_sequence(data, 'd9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5')
fixed = load_candidate(FIXED, FIXED_HASH)
old = read_split(ROOT / 'data/v14_structured_dev.tsv')
seen = {semantic_signature(row) for row in read_split(PATHS[0])}
for row in old:
    row['composition'] = 'seen' if semantic_signature(row) in seen else 'unseen'
new = annotated(ROOT / 'data/v15_sequence_dev.tsv')

def native(text, overlap=True):
    items = model.hybrid_readings(text, filter_overlap=overlap)
    try:
        _ground(text, items)
    except ValueError:
        return []
    return items

def old_relation(text):
    previous = {_quantity_span(item): item for item in fixed_predictions(text, fixed)}
    return [{**item, **{key: previous[_quantity_span(item)][key] for key in ('kind', 'reading')}}
            if _quantity_span(item) in previous else item for item in native(text)]

def bounded_volume(text):
    baseline = native(text)
    by_span = {_quantity_span(item): item for item in native(text, False)}
    for index, item in enumerate(baseline):
        lo, hi = _quantity_span(item)
        extended = by_span.get((lo, hi + 1))
        if (extended and re.fullmatch(r"[0-9〇零一二两兩三四五六七八九十百千万萬亿億]+升", text[lo:hi + 1])
                and all(other is item or not (left < hi + 1 and lo < right)
                        for other in baseline for left, right in [_quantity_span(other)])):
            # Keep the host's reading and relation. Test only the span hypothesis.
            baseline[index] = {**item, "parts": {**item["parts"], "quantity": extended["parts"]["quantity"]}}
    try:
        _ground(text, baseline)
    except ValueError:
        return native(text)
    return baseline


def main():
    synthetic = corpus()['dev']
    for name, arm in {'v14': lambda t: fixed_predictions(t, fixed), 'native': native,
                      'unfiltered': lambda t: native(t, False), 'fixed_relation': old_relation, 'bounded_volume': bounded_volume}.items():
        a = evaluate(lambda t, _: [(*_quantity_span(p), p['kind']) for p in arm(t) if p['kind'] != 'none'], synthetic)
        b = structure_metrics(lambda t: {_quantity_span(p): ([p['kind']], p['reading'], p['parts']) for p in arm(t)}, old)
        c = composed_metrics(new, arm)
        print(name, [a[k] for k in ('exact','hard_relation_misses','spurious_hard','extra_span_proposals')],
              [b[k] for k in ('required_structure_exact','hard_miss','hard_false_proposal')],
              [c[k] for k in ('required_frame_exact','combined_scope_exact','anchor_recall','extra_anchors','hard_false_proposal','hard_miss')])
    for story, line, text, tags, _ in new:
        gold = {(l, h) for role, l, h in tagged_spans(tags) if role == 'quantity'}
        blocked = {_quantity_span(p) for p in native(text, False)} - {_quantity_span(p) for p in native(text)}
        for lo, hi in sorted(gold & blocked):
            print(story, line, (lo, hi, text[lo:hi]), [(l,h,text[l:h]) for l,h in map(_quantity_span,native(text)) if l < hi and lo < h])


if __name__ == "__main__":
    main()
