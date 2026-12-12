"""Post-development structural probes, separate from frozen decisions."""
from collections import defaultdict
from functools import lru_cache
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter
import tracemalloc

from psychohistory.plan_rules import derive, package_bytes
from verify_cg06 import cases, run
from stop_cg06 import experiment


def probes():
    checks = defaultdict(list)
    def check(label, result):
        checks[label].append(bool(result))

    for i, (_, story, expected) in enumerate(cases()):
        q = run(story)
        ir = q['semantic_ir']
        events = ir['events']
        check('entry', q.get('version') == '1.3.0')
        check('identity', {o['name'] for o in ir['objects'] if o['type']=='task'} == {'甲', '乙'})
        check('attributes', [(e.get('subject'), e.get('attribute')) for e in events[2:6]] ==
              [('甲', '费用'), ('甲', '耗时'), ('乙', '费用'), ('乙', '耗时')])
        check('units', [e.get('unit') for e in events[:6]] == ['元', '分钟']*3)
        check('period', ir['period']=='本周')
        check('qualification', q['authority']=='NONE' and (ir['qualification']=='trial') == (expected!='UNKNOWN'))
        check('question', bool(q.get('question')) == (expected=='UNKNOWN'))
        if i in [9,10,11]:
            check('nonfact', events[-1].get('evidence') == ['reported','estimate','negation'][i-9])
        if i in [15,16,17]:
            check('scope', ir['depth']==int(i==15) and (i!=17 or
                  [w['status'] for w in q.get('worlds', [])]==['FAIL', 'PASS']))
        if i in [3,18,19,20]:
            fact = {3:['depends','乙','甲'], 18:['serves','甲','目标:求职'],
                    19:['serves','乙','目标:求职'], 20:['serves','乙','目标:学习']}[i]
            atoms = [r.get('atom') for r in q['derivations']]
            check('relation', fact in atoms)
            check('inference', ['needs' if i==3 else 'supports', *fact[1:]] in atoms)
        if i in [30,31,32]:
            check('open', events[-1].get('use') == 'display' and
                  events[-1]['attribute']==['通勤','收入','难度'][i-30])
        if expected!='UNKNOWN':
            totals = {6:[105,300],8:[100,300],27:[90,300],28:[110,420],
                      33:[90,240]}.get(i, [110,300])
            limits = {1:[110,300],2:[110,240],12:[110,300],13:[105,300],14:[113,300],
                      15:[120,300],20:[120,300],21:[110,300]}.get(i,[100,300])
            check('math', q.get('totals')==totals and q.get('limits')==limits)
            check('methods', q.get('methods')==['closure/1','joint-sum/1','gap/1','maximal-sets/1']+
                  (['absolute-error/1'] if i in [27,28] else []))
            check('explanation', q['explanations'][0]==
                  f'本周合计需{totals[0]}元、{totals[1]}分钟，可用{limits[0]}元、{limits[1]}分钟。')
            if '/' in story:
                check('revision', events[-1]['revision']==story.count('/')+1 and q['totals']==totals)
    return {key: [sum(values),len(values)] for key, values in checks.items()}


def bench():
    nodes = {str(i):'task' for i in range(7)} | {'g':'goal'}
    @lru_cache(16)
    def cached(facts):
        return derive(nodes, facts, 'needs')

    measurements = {}
    for mode in ('forward','goal','cached'):
        tracemalloc.start()
        start = perf_counter()
        counts = []
        for _ in range(10):
            for n in range(7):
                facts = tuple([(('depends', str(i), str(i+1)), True, str(i)) for i in range(n)] +
                              [(('serves','0','g'), True,'goal')])
                graph = cached(facts) if mode=='cached' else derive(nodes,facts,None if mode=='forward' else 'needs')
                edges = {(x,y) for p,x,y in graph.proof if p=='needs'}
                assert edges == {(str(i),str(j)) for i,j in product(range(n+1), repeat=2) if i<j}
                counts.append(len(edges))
        measurements[mode] = [len(counts),perf_counter()-start,tracemalloc.get_traced_memory()[1]]
        tracemalloc.stop()
    return measurements


if __name__ == '__main__':
    data = package_bytes()
    cold = []
    for _ in range(3):
        start = perf_counter()
        subprocess.run([sys.executable, '-c', 'from verify_cg06 import run, BASE; assert run(BASE)["totals"] == [110,300]'], check=True)
        cold.append(perf_counter()-start)
    print(json.dumps(dict(probes=probes(), graph=bench(), cold_seconds=cold,
                          stop=list(experiment()), package_bytes=len(data), sha256=sha256(data).hexdigest()), indent=2))
