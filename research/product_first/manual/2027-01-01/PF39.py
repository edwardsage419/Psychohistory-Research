"""PF39 | 2027-01-01 | synthetic public development, NOT_ADMITTED
PYTHONPATH=check python PF39.py alongside PF38 3ffaa3cb + dependencies.
CG13 proposed contract, not authorization. Inputs: trusted PF38 snapshot,
revision, explicitly permitted payment alternatives. Outputs: read-only
conditional day/account balances (cents), never payment or authorization.
"""
from PF38 import parse,edit,evaluate
from itertools import product
import re

def change(plan,text,expected,current,focus=None):
    if current!=expected:return None
    # Recognize complete clauses; no partial application of negation/conditions.
    rules=[(r'(印刷|装订)(?:就用|刷|换成|改用)([AB])卡','改用','卡'),
           (r'(印刷|装订)(?:挪到|改到|放到)(周六|周日)','改到',''),
           (r'(印刷|装订)(?:现在要|改为|改成)([0-9]+)元','改为','元')]
    if focus in plan['jobs'] and re.fullmatch(r'(?:它)?(?:改用[AB]卡|改到周[六日])',text):
        text=focus+text.removeprefix('它')
    if m:=re.fullmatch(r'(周[六日])再做(印刷|装订)',text):
        text=m[2]+'改到'+m[1]
    if m:=re.fullmatch(r'用([AB])卡付(印刷|装订)',text):
        text=m[2]+'改用'+m[1]+'卡'
    for pattern,verb,unit in rules:
        if m:=re.fullmatch(pattern,text):
            return edit(plan,m[1]+verb+m[2]+unit)

def compare(plan,allowed):
    # Only original refund may be uncertain. No likelihood assigned.
    if not allowed or not set(allowed)<=set('AB'):return None
    out={}
    for account in sorted(set(allowed)):
        candidate=edit(plan,'装订改用'+account+'卡')
        out[account]={}
        for status in ['pending','settled']:
            candidate['events'][1][3]=status
            out[account][status]=evaluate(candidate)
    return out

def needs_question(table,goal):
    # Any feasible choice vs. entire feasible set; no implicit goal.
    sets=[{a for a in table if table[a][s][0]=='SCHEDULED'} for s in ('pending','settled')]
    if goal=='any':return bool(sets[0])!=bool(sets[1])
    if goal=='all':return sets[0]!=sets[1]
    raise ValueError('scope required')

if __name__=='__main__':
    base=parse('A卡500元，B卡200元，A卡已付240元，该笔退款60元未到账，周六印刷用A卡120元，周日装订用A卡150元，各1小时，印刷在先')
    styles=['装订改用B卡','装订就用B卡','装订刷B卡','装订换成B卡','用B卡付装订','它改用B卡','改用B卡',
            '装订改到周六','装订放到周六','装订挪到周六','周六再做装订','改到周六',
            '装订现在要140元','装订改为140元','装订改成140元']
    def correct(i,v):
        return v and v['jobs']['装订']==(['周日','B',15000] if i<7 else ['周六','A',15000] if i<12 else ['周日','A',14000]) and v['events']==base['events'] and v['jobs']['印刷']==base['jobs']['印刷']
    print('PF38',sum(bool(correct(i,edit(base,t))) for i,t in enumerate(styles)))
    for i,t in enumerate(styles):
        assert correct(i,change(base,t,3,3,'装订'))
        assert change(base,t,2,3,'装订') is None
    for t in ['改用B卡','它改到周六','不要用B卡付装订','装订刷B卡或A卡','如果便宜装订刷B卡','装订改成140美元','装订刷B卡再改到周六']:
        assert change(base,t,3,3) is None
    ask=[0,0]
    for b,c in product((100,150,200),(100,140,150,200,201)):
        p=edit(base,f'装订改为{c}元')
        p['opening']['B']=100*b
        table=compare(p,'AB')
        for a,s in product('AB',('pending','settled')):
            status,net=table[a][s]
            expected={'A':100*(140+60*(s=='settled')-c*(a=='A')),'B':100*(b-c*(a=='B'))}
            assert net==expected and status==('SHORT' if min(expected.values())<0 else 'SCHEDULED')
        assert needs_question(table,'any')==(max(140,b)<c<=200)
        assert needs_question(table,'all')==(140<c<=200)
        for i,g in enumerate(('any','all')):ask[i]+=needs_question(table,g)
    print('styles 15 stale 15 reject 7 balances 60 questions',ask)
    print(compare(base,'AB'))
# CG13 integration: keep original text alongside canonical operation and scope;
# invalidate focus on ambiguity or revision. Never persist hypothetical settlement.
# Require explicit confirmation, immutable paid events, replay after restart.
# Regress PF34 errors, PF35 quantity, PF36 carry, PF37 allocation, PF38 history.
# Independent V set, native UI and timing unavailable; these are template tests.
# Observed PF38 3/15, PF39 15/15 with explicit focus, 15 stale and 7 unsupported rejected.
# 60/60 status and balance pairs. Questions: any 3/15, all 6/15.
# A pending -10/200; settled 50/200. B pending 140/50; settled 200/50 yuan.
