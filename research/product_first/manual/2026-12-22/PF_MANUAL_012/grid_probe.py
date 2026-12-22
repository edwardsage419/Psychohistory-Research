"""Independent arithmetic/schedule oracle for generated public 2-task family.
No PF11 solver helper/role parser used for expected outcomes.
Fixed one-hour slots; chosen tasks have exact 60-minute lengths and a total
two-hour contiguous horizon. 15-minute search cannot create extra capacity:
nonoverlap covering exactly two hours forces starts at 0 and 60.
"""
from itertools import product,permutations
from tempfile import TemporaryDirectory
from pathlib import Path
from datetime import datetime,timezone
from probe import host,start,binding,NOW
from language_dated import LanguageGateway
import json, time

def oracle(a,b,res,transfer,arrival,pa,pb):
    # 10:00 and 11:00 task starts. If proposed transfer, B debit at
    # 10:00, A credit at 10:15 or 11:00. Same-instant debit precedes credit.
    def check(scenario):
        for order in permutations([(pa,20),(pb,30)]):
            events=[(0,order[0][0],-order[0][1]),(60,order[1][0],-order[1][1])]
            if scenario and transfer:events.extend([(0,'B',-transfer),(arrival,'A',transfer)])
            bal={'A':a,'B':b};floor={'A':res,'B':0}
            good=all(bal[k]>=floor[k] for k in bal)
            for _,account,delta in sorted(events,key=lambda x:(x[0],x[2]>=0)):
                bal[account]+=delta;good &= bal[account]>=floor[account]
            if good:return 'FEASIBLE'
        return 'INFEASIBLE'
    return [check(False),check(True) if transfer else None]
def grid():
    for a,b,res,transfer,arrival in product([19,20,30,50],[20,50],[0,1],[0,10],[15,60]):
        if transfer==0 and arrival==60:continue
        for pa,pb in [('A','B'),('B','A')]:
            text=f'本周我有50人民币和2小时，阅读要20人民币和1小时，写作要30人民币和1小时，A账户余额{a}人民币，B账户余额{b}人民币，A账户保留{res}人民币，B账户保留0人民币，阅读从{pa}账户付款，写作从{pb}账户付款，今天10点到12点有空，所有任务开始时付款'
            text=text.replace('所有任务开始时付款','各任务开始时付款')+'，只用上述账户，按列出时段试算，仅试算列出的新任务和事项'
            if transfer:text+=f'，计划今天10点从B账户转{transfer}人民币到A账户今天{ "10:15" if arrival==15 else "11点"}到账'
            yield text+'，这些事能不能一起做？',oracle(a,b,res,transfer,arrival,pa,pb)
def main():
    rows=[];ts=time.perf_counter()
    with TemporaryDirectory() as d:
        h=host(d,[NOW]);g=LanguageGateway(h)
        for text,expected in grid():
            v=start(h,text);z=g.review(binding(v));p=z.get('preview',{});actual=p.get('outcome_pair')
            rows.append(dict(text=text,expected=expected,actual=actual,status=z['status'],reason=z.get('reason'),match=z['status']=='REVIEW_REQUIRED' and actual==expected))
    result=dict(classification='PUBLIC_GENERATED_ORACLE_FAMILY',count=len(rows),matches=sum(x['match'] for x in rows),seconds=time.perf_counter()-ts,failures=[x for x in rows if not x['match']],rows=rows)
    Path(__file__).with_name('grid_results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
    print(json.dumps({k:v for k,v in result.items() if k!='rows'},ensure_ascii=False,indent=2))
if __name__=='__main__':main()
