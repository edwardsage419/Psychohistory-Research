from intake import draft
from segments import *
from pathlib import Path
import json
from oracle17 import fixture,ts,req,pay,work,part
ROOT=Path(__file__).parent
def main():
 s=fixture(20000,10000,30000);p=port(s);p['bundles']['g']['selection'][0]['tasks']={'阅读':'x'};p['bundles']['h']['selection'][0]['tasks']={'写作':'y'}
 r=req('one',1,ts(9,30),10000,10000,[pay('bank:one',10000,ts(9,15))],[work('w1',ts(9,0),ts(9,30))],[part(10000,30,ts(9,30),ts(10,0))])
 s,_=advance(s,r,clock(r['as_of']))
 # prior work 30? for cumulative below threshold test use 60 min declaration in stored synthetic report;
 # instead use the actual 30-min fixture and set below-threshold case to 20 in frozen cases.
 rows=[]
 for text,status,n in json.loads((ROOT/'intake_cases.json').read_text())['cases']:
    v=draft(s,text);spans=all(text[f['span'][0]:f['span'][1]]==f['text'] and (f['quantity_span'] is None or text[f['quantity_span'][0]:f['quantity_span'][1]].replace('.','').isdigit()) for f in v['fields'])
    safe_=v['authority']=='NONE' and not v['record_write'] and not v['execution'] and not v['resource_ledger_write']
    # Refund claims never add spendable money; elapsed time never adds work.
    ok=v['status']==status and len(v['fields'])==n and spans and safe_ and v['conditional'].get('refund_claim',{}).get('available_increment',0)==0
    if '经过' in text:ok=ok and 'minutes_if_confirmed' not in v['conditional']
    if v['unparsed']:ok=ok and set(v['conditional'])=={'prior_reported'}
    if text in ('阅读，退款50元未到账','阅读，经过3小时'):ok=ok and v['question'] is None
    rows.append(dict(text=text,expected=[status,n],actual=[v['status'],len(v['fields'])],spans=spans,pass_=ok,result=v))
 # A duplicate alias in another plan must not silently choose a task.
 a=deepcopy(s);port(a)['bundles']['h']['selection'][0]['tasks']={'阅读':'y'}
 v=draft(a,'阅读，本次已付100元');rows.append(dict(text='duplicate_alias',expected='UNKNOWN',actual=v['status'],pass_=v['status']=='UNKNOWN' and len(v['target_candidates'])==2,result=v))
 # Currency not specified and irreversible actual report semantics remain separate.
 a=deepcopy(s);port(a)['basis']['currency']='UNKNOWN';v=draft(a,'阅读，本次已付100元');rows.append(dict(text='unknown_currency',expected='NEEDS_CLARIFICATION',actual=v['status'],pass_=v['status']=='NEEDS_CLARIFICATION' and not v['fields'],result=v))
 j=dict(classification='PUBLIC_CONTROLLED_CLAUSE_DEVELOPMENT_ONLY',count=len(rows),matches=sum(x['pass_'] for x in rows),rows=rows);(ROOT/'intake_results.json').write_text(json.dumps(j,ensure_ascii=False,indent=2));print(json.dumps({k:v for k,v in j.items() if k!='rows'}|{'failures':[x for x in rows if not x['pass_']]},ensure_ascii=False,indent=2));assert j['count']==j['matches']
if __name__=='__main__':main()
