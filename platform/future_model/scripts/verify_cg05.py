"""Predefined fictional author cases. Families 7–8 reserved for one diagnostic."""
import json
import sys
import time
import tracemalloc
from psychohistory.decision_query import RawTurn, replay, CONFIRM, query_entry

# family, turns, requested key, outcome, exact normalized endpoints
DATA = """1|面试和搬家能一起做吗？面试费用200人民币，搬家费用300人民币，本月预算最多500人民币|@joint|PASS|500
1|进修耗时3小时。下周时间不超过170分钟。进修是否可行？|进修|FAIL|180
1|租房费用400美元，本月预算少于400美元，租房是否可行？|租房|FAIL|400
2|转岗需要2小时，本周时间最多120分钟，转岗是否可行|转岗|PASS|120
2|复试需要80人民币。复试是否可行？本周预算最多70人民币|复试|FAIL|80
2|一次性预算最多30欧元，车票需要25欧元，车票是否可行|车票|PASS|25
3|云杉研习用时90分钟，星砂耗时1.5小时。本周时间最多3小时，云杉研习与星砂能否同时做|@joint|PASS|180
3|鹭湾费用100至140人民币，本月预算最多120人民币，鹭湾是否可行|鹭湾|UNKNOWN|100:140
3|下月时间最多1小时，织云需要61分钟，织云是否可行|织云|FAIL|61
4|搬家费用50美元，本月预算最多100人民币，搬家是否可行|搬家|UNKNOWN|-
4|书费需要50元，本月预算最多80人民币，书费是否可行|书费|UNKNOWN|-
4|朋友说课程费用20人民币，本周预算最多40人民币，课程是否可行|课程|UNKNOWN|-
5|备考耗时2小时，本周时间最多3小时，备考是否可行/备考耗时增加90分钟|备考|FAIL|210
5|培训费用100人民币，本月预算最多120人民币，培训是否可行/假设培训费用增加40人民币/返回原条件|培训|PASS|100
5|出差费用80人民币，本周预算最多90人民币，出差是否可行/出差费用没有减少20人民币|出差|UNKNOWN|-
6|网课需要30分钟，本周时间最多2小时，自习耗时1小时，网课和自习哪个更省时间|@comparison|网课|-
6|夜班费用70人民币，白班费用60人民币，本月预算最多100人民币，夜班和白班哪个更省钱|@comparison|白班|-
6|本周预算最多90人民币，书费用40人民币，餐费用60人民币，书和餐能一起做吗|@joint|FAIL|100
7|本月，预算最多400人民币，房租需300人民币，水电需120人民币，房租和水电能一起做吗|@joint|FAIL|420
7|每周，时间最多4小时，瑜伽需30分钟，瑜伽是否可行|瑜伽|PASS|30
7|每月，预算最多10美元，订阅需8欧元，订阅是否可行|订阅|UNKNOWN|-
8|本周面试耗时30分钟，时间不超过1小时，面试是否可行|面试|PASS|30
8|下月差旅费用150美元，预算最多100美元，差旅是否可行|差旅|FAIL|150
8|本月书费需要30人民币，预算最多40人民币，书费是否可行/假设书费费用增加20人民币|书费|FAIL|50"""


def run(mode):
    tracemalloc.start()
    start = time.perf_counter()
    rows = []
    for line in DATA.splitlines():
        family, story, key, expected, total = line.split('|')
        if int(family) > 6 and '--diagnostic' not in sys.argv:
            continue
        texts = story.split('/') + [CONFIRM]
        turns = [RawTurn(t, 'b'*32, i+1, i, 0) for i, t in enumerate(texts)]
        result = {}
        if query_entry(texts[0]):
            result = replay(turns, revision=len(turns), model_diagnostics=False)
        if mode == 'hybrid':
            from psychohistory.cognition import search
            result = search(turns)
        answer = result.get('outcomes', {}).get(key, 'UNKNOWN')
        checks = result.get('candidates', [{}])[0].get('checks', {}).get(key)
        bounds = checks[0]['total'] if isinstance(checks, list) else None
        rows.append([family, answer, bounds, answer == expected and
                     (total == '-' or bounds == (total.split(':')*2)[:2]), bool(result.get('question'))])
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    return dict(mode=mode, rows=rows, correct=sum(r[3] for r in rows),
                seconds=time.perf_counter()-start, peak_bytes=peak)


if __name__ == '__main__':
    print(json.dumps(run(sys.argv[1]), ensure_ascii=False))
