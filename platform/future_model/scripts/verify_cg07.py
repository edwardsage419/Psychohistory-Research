"""Public author fixtures. Each row has explicit reference slots, no production parser."""
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path
from psychohistory.decision_query import RawTurn, query_entry, replay

# family|turns|window|currency|money,time(min)|task:money,time ...|dependent> prerequisite|obligation
DEV = """speech|我这周只有100块钱和5个小时，想读书也想跑步，读书要60块和2个小时，跑步需要50块和3个小时，这两件事能不能一起做？/币种是人民币|本周|CNY|100,300|读书:60,120 跑步:50,180||
currency|本月预算500元，时间10小时，游泳费用30元，耗时40分钟，够吗|本月|UNKNOWN|500,600|游泳:30,40||currency
inversion|下周200美元是预算，3小时是可用时间，骑车要20美元和90分钟，够吗|下周|USD|200,180|骑车:20,90||
active|本周预算80人民币，时间3小时，采集要40人民币和1小时，分析要40人民币和2小时，分析依赖采集，能一起做吗|本周|CNY|80,180|采集:40,60 分析:40,120|分析>采集|
passive|本周预算80人民币，时间3小时，采集要40人民币和1小时，分析要40人民币和2小时，分析被采集依赖，能一起做吗|本周|CNY|80,180|采集:40,60 分析:40,120|采集>分析|
topic|写作需要2小时和10欧元，本月预算20欧元，时间90分钟，够吗|本月|EUR|20,90|写作:10,120||
zero|今天预算0人民币，可用时间1小时，散步0人民币和60分钟，够吗|今天|CNY|0,60|散步:0,60||
fraction|明天预算10美元，时间1.5小时，演练需要10美元和91分钟，够吗|明天|USD|10,90|演练:10,91||
chinese|下月预算三百人民币，时间五小时，陶艺要八十人民币和两小时，够吗|下月|CNY|300,300|陶艺:80,120||
group|本月预算1,200美元，时间8小时，搬家要1,250美元和6小时，够吗|本月|USD|1200,480|搬家:1250,360||
fuzzy|本周预算若干元，时间4小时，排练要30元和1小时，够吗|本周|UNKNOWN|?,240|排练:30,60||quantity
range|本周预算20到40美元，时间1小时，午餐需要30美元和40分钟，够吗|本周|USD|?,60|午餐:30,40||quantity
estimate|本月预算约200人民币，时间8小时，检修需要210人民币和6小时，够吗|本月|CNY|?,480|检修:210,360||quantity
mixed|每周预算100美元，每月时间5小时，上课要30美元和2小时，够吗|每周|USD|100,300|上课:30,120||period
missing|今天时间30分钟，接站要20人民币和45分钟，够吗|今天|CNY|?,30|接站:20,45||missing
unit|本月预算90欧元，时间4小时，乐团要20美元和60分钟，够吗|本月|UNKNOWN|90,240|乐团:20,60||mixed
report|听说本周预算100人民币，时间3小时，补课要60人民币和2小时，够吗|本周|CNY|100,180|补课:60,120||scope
negation|今天预算10美元，时间2小时，登山要5美元和1小时，不去登山，够吗|今天|USD|10,120|登山:5,60||scope
choice|下月预算300人民币，时间4小时，画画要200人民币和2小时，唱歌要200人民币和1小时，画画或唱歌，够吗|下月|CNY|300,240|画画:200,120 唱歌:200,60||scope
open|明天预算30美元，时间2小时，露营要20美元和1小时，露营的舒适度为低，够吗|明天|USD|30,120|露营:20,60||property
revision|本周预算50欧元，时间3小时，维修要60欧元和2小时，够吗/更正维修费用为45欧元|本周|EUR|50,180|维修:45,120||
pronoun|下周预算60美元，时间90分钟，绘图要20美元和2小时，够吗/更正它耗时为1小时|下周|USD|60,90|绘图:20,60||
layer|本月预算100人民币，时间1小时，听课要80人民币和2小时，够吗/假设时间为3小时/退出假设|本月|CNY|100,60|听课:80,120||
refusal|本周预算20元，时间2小时，午饭要15元和1小时，够吗/不想回答|本周|UNKNOWN|20,120|午饭:15,60||refused
duplicate|今天预算20美元，时间2小时，阅读要10美元和1小时，阅读要15美元和2小时，够吗|今天|USD|20,120|阅读:10,60||identity
cycle|本周预算50美元，时间2小时，甲要10美元和30分钟，乙要15美元和1小时，甲依赖乙，乙依赖甲，够吗|本周|USD|50,120|甲:10,30 乙:15,60|甲>乙 乙>甲|cycle
chain|下月预算40欧元，时间4小时，查资料要10欧元和1小时，起草要15欧元和2小时，审核要20欧元和1小时，审核依靠起草，起草依赖查资料，够吗|下月|EUR|40,240|查资料:10,60 起草:15,120 审核:20,60|审核>起草 起草>查资料|
weekly|每周预算90人民币，时间4小时，健身花50人民币，用时3小时，够吗|每周|CNY|90,240|健身:50,180||
ellipsis|今天我有2小时和80美元，修车花费60美元，占用1小时，够吗|今天|USD|80,120|修车:60,60||
bound|本周预算至少20欧元，时间3小时，采购要25欧元和1小时，够吗|本周|EUR|?,180|采购:25,60||quantity"""
DIAG = """split|下个月我有五小时，另有三百美元，研习需要两小时和一百美元，能一起做吗|下月|USD|300,300|研习:100,120||
reverse|下周可用时间为120分钟，80欧元是共同预算，录音耗时100分钟，费用90欧元，够吗|下周|EUR|80,120|录音:90,100||
passive2|今天有100美元和5小时，磨豆要2美元和5分钟，冲泡要5美元和10分钟，磨豆被冲泡所依赖，够吗|今天|USD|100,300|磨豆:2,5 冲泡:5,10|冲泡>磨豆|
moneyfirst|本月人民币400元是预算，时间6小时，学琴要人民币350元和4小时，够吗|本月|CNY|400,360|学琴:350,240||
suffix|明天预算是四十美元，时间为两小时，缝补的费用是三十美元，耗时为一小时，够吗|明天|USD|40,120|缝补:30,60||
ref|本周预算100美元，时间2小时，测量要20美元和2小时，制图要60美元和1小时，够吗/更正另一个耗时为30分钟|本周|USD|100,120|测量:20,30 制图:60,60||
uncertain|下周只有一些元和3小时，约会要50元和2小时，够吗|下周|UNKNOWN|?,180|约会:50,120||quantity
conflict|每月预算50美元，时间4小时，每周练习要10美元和2小时，够吗|每月|USD|50,240|练习:10,120||period
quote|据说下周预算20欧元，可用时间60分钟，体检花费15欧元，用时50分钟，够吗|下周|EUR|20,60|体检:15,50||scope
twice|本周预算40美元，时间2小时，修剪要10美元和30分钟，够吗/更正它费用为50美元/更正它耗时为1小时|本周|USD|40,120|修剪:50,60||
post|翻译花30美元，耗时2小时，今天只有1小时和80美元，够吗|今天|USD|80,60|翻译:30,120||
chain2|明天预算10美元，时间3小时，装箱要2美元和50分钟，寄件要9美元和半小时，寄件依赖装箱，够吗|明天|USD|10,180|装箱:2,50 寄件:9,30|寄件>装箱|"""


def pair(s):
    return [None if x == '?' else int(x) for x in s.split(',')]


def score(data):
    counts = Counter()
    for row in data.splitlines():
        family, story, period, currency, limits, tasks, edges, issue = row.split('|')
        costs = {k: pair(v) for k, v in (s.split(':') for s in tasks.split())}
        ref = dict(period=period, currency=currency, limits=pair(limits), costs=costs,
                   edges=[s.split('>') for s in edges.split()], issue=issue)
        turns = [RawTurn(t, 'b'*32, i+1, i, 0) for i, t in enumerate(story.split('/'))]
        try:
            r = replay(turns, revision=len(turns)) if query_entry(turns[0].text) else {}
        except Exception as exc:
            print(family, repr(exc))
            r = {}
        ir = r.get('semantic_ir', {})
        actual = r.get('outcomes', {}).get('@joint')
        structure = ir.get('frame') == ref
        coverage = all(any(e.get('revision') == t.revision and e.get('text') == t.text[a:b]
                           and a <= i < b for e in ir.get('events', [])
                           for a,b in [e.get('span',(0,0))])
                       for t in turns for i,c in enumerate(t.text) if c not in '，。；？')
        ask = bool(r.get('question'))
        needed = bool(issue and issue != 'refused')
        math = False
        if not issue:
            totals = list(map(sum, zip(*costs.values())))
            gap = [max(0,x-y) for x,y in zip(totals,pair(limits))]
            expected = 'FAIL' if any(gap) else 'PASS'
            math = r.get('totals') == totals and r.get('deficit') == gap
        else:
            expected = 'UNKNOWN'
        method = ('joint-sum/1' in r.get('methods',[])) == (not issue) and bool(r)
        end = structure and coverage and method and actual == expected and (issue or math) and ask == needed and r.get('authority') == 'NONE'
        counts.update(dict(n=1, structure=structure, coverage=coverage, unknown=bool(issue and actual=='UNKNOWN'),
                           unsafe=actual=='PASS' and expected!='PASS', refused=expected=='PASS' and actual!='PASS',
                           necessary=needed and ask, redundant=ask and not needed, math=math, method=method,
                           end=bool(end), unknown_n=bool(issue), math_n=not issue, necessary_n=needed, pass_n=expected=='PASS'))
        if not end:
            print(family, ir.get('frame'), actual)
    print(hashlib.sha256(data.encode()).hexdigest(), dict(counts))


if __name__ == '__main__':
    score(DIAG if '--diagnostic' in sys.argv else DEV)
