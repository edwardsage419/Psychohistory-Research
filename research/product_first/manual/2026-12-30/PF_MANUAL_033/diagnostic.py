"""PF manual research. Fixed public diagnostic, no holdout or user data.
PF_MANUAL_033 (2026-12-30). Public synthetic author diagnostics. NOT_ADMITTED.
No training, product code changes, new packages, data from real users or charge.
Run on Python 3.12 with the PF32 module paths and its matching CG11 imports.
Alternative from a clean manual branch checkout, using a separate CG11 checkout:
  root="$PWD/research/product_first/manual"
  export PYTHONPATH="$CG11/platform/future_model/src"
  for d in 006 007 009 010 011 012 013 014 023 024 025 028; do
      for dir in "$root"/*/PF_MANUAL_$d; do export PYTHONPATH="$dir:$PYTHONPATH"; done
  done
  python "$root/2026-12-30/PF_MANUAL_033/diagnostic.py" > /tmp/pf033.json
Manual 7d04fa47ab9a870cc559b0d3c775d7a83b9f28fe. CG11 9b2695b698ad9a7ce69807cc0fb28f29a41bf28c.
Sources matched against PF32 runtime_receipt.json. Private V material not used.
Reference on Python 3.12.16, SHA256 of output:
b133a4a1a765aa67c980c7c24a9e750aba10b0e3c19a063192b828ca11732a40

Results: PF23 controls 9/9 requested numbers, rephrasings 0/9, nine clarifications.
PF28 on typed two-period inputs 243/243, including witness checks. Totals plus
fixed windows 199/243, deadline first fit 223/243, eight-row formula 243/243.
The formula comparator was added after initial results. The first three scores
and every original input/output were rechecked unchanged. The formula is code,
not a measured spreadsheet UI. No claim of superiority. These 243 variations
share a single problem family. Language pairs were authored after reading the
grammar and probe a boundary. They cannot estimate prevalence, user value,
full PF32 performance or independent generalization.

Proposed next evaluation: compare the same raw requests plus revisions with
a reusable editable spreadsheet and the strongest available frozen baseline.
Keep typed solver accuracy separate from full journeys. Score all 60 or more
isolated tasks in three groups, with hard constraints, follow-ups, time and
re-entry counts. Do not reuse these diagnostic items as independent data.
Amounts in minor currency units, time in minutes. No write to any ledger.
"""
import itertools as it
import json
from collections import Counter
from intent23 import evaluate
from joint28 import solve_group

# Same information per pair. Score the requested numerical result, not merely parser acceptance.
pairs=[
('本月有860元，必须保留230元，想买410元的书架和260元的台灯，够吗？','这个月能花860元，其中230元得留着。书架410元，台灯260元，一起买差多少？','cash',4000),
('今天有350元，想买330元的球鞋，还有90元退款没到账，够吗？','今天能用的有350元，90元退款还没来，买双330元的球鞋够不够？','cash',0),
('本周有7小时，必须保留2小时，想游泳3小时和阅读3小时，能一起做吗？','这周总共7小时，先给老任务留2小时。游泳和阅读各3小时，时间够不够？','minutes',60),
('本月有900元，想买580元的背包和390元的耳机，够吗？|耳机价格改成310元。','本月有900元，想买580元的背包和390元的耳机，够吗？|耳机现在只卖310元了，重新算一下。','cash',0),
('这周有8小时，想写作5小时和绘画2小时，能一起做吗？|这周只有6小时。','这周有8小时，想写作5小时和绘画2小时，能一起做吗？|临时有事，这周总共就剩6小时能用，还够吗？','minutes',60),
('今天有4小时，想练琴90分钟和阅读120分钟，够吗？','今天空出4小时，练琴90分钟，再读书120分钟，安排得下吗？','minutes',0),
('上周计划投入5小时练琴，实际用了3小时。','上周练琴原定5小时，最后只练了3小时。','review',-120),
('上月计划跑步180分钟，实际投入了4小时。','上个月给跑步定了180分钟，实际跑了4小时。','review',60),
('上周计划阅读4小时，实际记录了240分钟。','上周看书记了240分钟，跟原定4小时差多少？','review',0)]
def language():
    out=[]
    for i,(a,b,d,v) in enumerate(pairs,1):
        for name,phrase in [('control',a),('rewrite',b)]:
            r=evaluate(phrase.split('|'))
            if d=='review':
                value=r.get('delta_minutes')
                ok=r['status']=='REVIEW_READY' and r['learning_outcome'] is None
            else:
                vals=[w['shortfall'] for k,w in r.get('dimensions',{}).items() if k.startswith(d)]
                value=vals[0] if len(vals)==1 else None
                ok=r['status']==('INSUFFICIENT' if v else 'FEASIBLE_FOR_REPORTED_RESOURCE_ONLY')
            out.append(dict(pair=i,group=name,text=phrase,dimension=d,expected=v,actual=value,status=r['status'],
                            correct=ok and value==v and r.get('record_write') is False,question=r.get('question')))
    return out

# Two periods. Each task needs one intact period, two shared constraints.
# All individual caps equal shared caps, so no extra limits hidden from comparators.
def run(caps,costs,windows):
    def period(c):
        return dict(capacity=dict(cash_minor=c[0]*100,minutes=c[1]*60),mandatory=dict(cash_minor=0,minutes=0))
    ps=list(map(period,caps))
    group=['A','B']
    plans={k:dict(reconciliation_required=False,scenario=dict(periods=ps)) for k in group}
    nodes={str(i):dict(owners=[group[i%2]],refs=[dict(record=group[i%2],task=str(i))],label=str(i),
                      cash_minor=c*100,minutes=t*60,earliest=min(windows[i]),latest=max(windows[i]),predecessors=[])
           for i,(c,t) in enumerate(costs)}
    res=solve_group(nodes,plans,dict(periods=ps),group)
    # Independent complete enumeration over assignments
    def fits(a):
        return all(sum(costs[i][d] for i,q in enumerate(a) if q==p)<=caps[p][d]
                   for p in range(2) for d in range(2))
    valid=[a for a in it.product(*windows) if fits(a)]
    # Two transparent spreadsheet rules: totals + mandatory windows, and first fit by deadline.
    totals=all(sum(c[d] for c in costs)<=sum(c[d] for c in caps) for d in range(2))
    bounds=totals and all(sum(costs[i][d] for i,w in enumerate(windows) if w==[p])<=caps[p][d]
                          for p in range(2) for d in range(2))
    greedy=[None]*len(costs)
    for i in sorted(range(len(costs)),key=lambda i:(max(windows[i]),len(windows[i]),i)):
        for p in windows[i]:
            greedy[i]=p
            if fits(greedy):break
        else:
            greedy[i]=None
            break
    g=None not in greedy
    # A stronger, fixed spreadsheet: eight rows, one for each allocation to period 1.
    # Independently check period 2 by subtraction, including any forced third task.
    assert len(costs)==3 and windows[:2]==[[0,1],[0,1]]
    table=False
    for mask in range(8):
        if int(not(mask & 4)) not in windows[2]:continue
        cash=sum(c[0] for i,c in enumerate(costs) if mask & (1<<i))
        hours=sum(c[1] for i,c in enumerate(costs) if mask & (1<<i))
        if (sum(c[0] for c in costs)-caps[1][0]<=cash<=caps[0][0] and
            sum(c[1] for c in costs)-caps[1][1]<=hours<=caps[0][1]):
            table=True

    y=bool(valid)
    v={'INFEASIBLE':False,'FEASIBLE_UNDER_DECLARED_COMMON_AND_PLAN_CAPS':True}.get(res['status'])
    witness=None if v!=True else tuple(next(w['period'] for w in res['witness'] if w['task']==str(i)) for i in range(len(costs)))
    return dict(caps=caps,costs=costs,windows=windows,truth=y,table=table,bounds=bounds,greedy=g,solver=v,witness=witness,
        solver_ok=(v==y and (not v or witness in valid) and res['record_write']==False),legal=valid)
def trial():
    rows=[]
    for a,b,t,u in it.product([300,400,500],[300,400,500],[2,3,4],[2,3,4]):
        for w in [[0,1],[0],[1]]:
            rows.append(run([(a,t),(b,u)],[(200,1),(200,2),(300,2)],[[0,1],[0,1],w]))
    return rows
if __name__=='__main__':
    l=language()
    rows=trial()
    summary=dict(language={k:dict(Counter('correct' if x['correct'] else x['status'] for x in l if x['group']==k))
                           for k in ('control','rewrite')},cases=len(rows),feasible=sum(x['truth'] for x in rows),
                 solver_checks=sum(x['solver_ok'] for x in rows))
    for k in ('bounds','greedy','table','solver'):
        summary[k]=dict(correct=sum(x[k]==x['truth'] for x in rows),
            false_yes=sum(x[k] is True and not x['truth'] for x in rows),
            false_no=sum(x[k] is False and x['truth'] for x in rows))
    print(json.dumps(dict(summary=summary,language=l,grid=rows),ensure_ascii=False,indent=2))
