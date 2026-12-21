"""Native host revision race and consent withdrawal race, public fictional strings.
No full scheduler/interleaving proof, storage concurrency or deployment test.
"""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from datetime import datetime,UTC
import json
from psychohistory.decision_conversation import ConversationHub
from psychohistory.decision_conversation_api import invoke
from psychohistory.decision_parser_registry import compositional_registry
from bridge import project,current

AS_OF='2026-12-21'
ORIGINAL='本月我有1000元可支配现金，已经确定有300元必要支出，想买450元的课程和350元的工具，都能买吗？'

def bind(v): return {k:v[k] for k in ('session_id','session_instance','revision')}

def race(h,v,texts,reverse=False):
    start=Barrier(2)
    def call(text):
        start.wait(timeout=5)
        try:return {'text':text,'view':invoke(h,'turn',{**bind(v),'text':text},release=True)}
        except Exception as e:return {'text':text,'error_type':type(e).__name__,'error':str(e)}
    with ThreadPoolExecutor(max_workers=2) as ex:
        order=[1,0] if reverse else [0,1];fs={i:ex.submit(call,texts[i]) for i in order};return [fs[i].result(timeout=15) for i in (0,1)]

def compact(r):
    if 'view' not in r:return r
    v=r['view'];b=project(v,AS_OF);return {'text':r['text'],'revision':v['revision'],'status':b['status'],'value':b['value'],'withdrawn':v.get('temporary_analysis_withdrawn',False)}

def main():
    h=ConversationHub(release_candidate_parsers=compositional_registry(),clock=lambda:datetime(2026,12,21,12,tzinfo=UTC));rows=[]
    for i in range(12):
        v=invoke(h,'start',{'question':ORIGINAL},release=True);initial=project(v,AS_OF)
        rr=race(h,v,['工具价格改成250元。','工具价格改成500元。'],reverse=bool(i%2));wins=[r for r in rr if 'view' in r];loss=[r for r in rr if 'view' not in r]
        ok=len(wins)==len(loss)==1 and loss[0].get('error_type') in ('ValueError','KeyError')
        if ok:
            actual=project(wins[0]['view'],AS_OF);exp=0 if '250' in wins[0]['text'] else -250
            # If native has a competing cost_max obligation, preserve conditional result.
            actual_value=actual['value'] if actual['status']!='NEEDS_ROLE_CONFIRMATION' else actual['conditional_result']['value']
            ok=actual_value==exp and not current(initial,wins[0]['view'],AS_OF) and not actual['ledger_write']
        rows.append({'kind':'competing_revisions','trial':i,'responses':[compact(r) for r in rr],'pass':ok})
    for i in range(12):
        v=invoke(h,'start',{'question':ORIGINAL},release=True);initial=project(v,AS_OF)
        rr=race(h,v,['工具价格改成250元。','撤回本次临时分析的授权。'],reverse=bool(i%2)); w=rr[1].get('view');ok=w is not None and w.get('temporary_analysis_withdrawn') is True and project(w,AS_OF)['status']=='WITHDRAWN' and not current(initial,w,AS_OF)
        if ok:
            try:invoke(h,'turn',{**bind(w),'text':'继续计算'},release=True);ok=False
            except (ValueError,KeyError,PermissionError): pass
        rows.append({'kind':'withdrawal_race','trial':i,'responses':[compact(r) for r in rr],'pass':ok})
    print(json.dumps({'classification':'PUBLIC_SYNTHETIC_ACTUAL_NATIVE_HOST_RACE_DIAGNOSTIC','rows':rows,'pass':sum(x['pass'] for x in rows),'n':len(rows),'concurrent_edit_response_counts':{kind:sum('revision' in x['responses'][0] for x in rows if x['kind']==kind) for kind in ('competing_revisions','withdrawal_race')}},ensure_ascii=False,indent=2))

if __name__=='__main__': main()
