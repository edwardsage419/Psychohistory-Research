"""Actual CG11 v9 router + server-owned ConversationHub with native schemas.
In-process ASGI transport, not external network or complete deployment auth middleware.
Public fictional examples only. Real temporary DecisionRecords for permission probes.
Requires exact source files under proper repository layout, PF1 solver, pinned dependencies.
"""
import asyncio, copy, json, platform, time, tempfile
from pathlib import Path
from datetime import datetime,UTC
import httpx, pydantic, fastapi
from fastapi import FastAPI
from psychohistory.decision_conversation import ConversationHub
from psychohistory.decision_conversation_api import router, RELEASE_PREFIX, invoke
from psychohistory.decision_parser_registry import compositional_registry
from psychohistory.decision_records import DecisionRecords
from bridge import project,current

AS_OF='2026-12-21'
ROOT=Path(__file__).parent

def binding(v): return {k:v[k] for k in ('session_id','session_instance','revision')}

def native_summary(v):
    t=v['semantic'].get('trial',{})
    return {'trial_answer':t.get('answer'),'trial_reason':t.get('reason'),'native_parameters':t.get('complete',{}).get('parameters'),
            'native_summary':v['summary'],'claims_count':len(v['claims']),
            'confirmed_count':sum(bool(c.get('confirmed_at')) for c in v['claims']),
            'analysis':v.get('analysis'),'partial_analysis':v.get('partial_analysis'),
            'resources':v.get('resources'),'shared_time':v['semantic'].get('shared_time'),
            'quantity_nodes':sum(q['kind']=='quantity' for t in v['semantic']['turns'] for q in t.get('candidates',[])),
            'withdrawn':v.get('temporary_analysis_withdrawn',False),'selected_plan':v.get('selected_plan')}

def denied(fn,types):
    try: fn()
    except types as e: return {'blocked':True,'type':type(e).__name__,'message':str(e)}
    except Exception as e: return {'blocked':False,'type':type(e).__name__,'message':str(e)}
    return {'blocked':False,'type':None}

async def main():
    fixtures=json.loads((ROOT/'cases.json').read_text())['cases'];rows=[];controls=[];guard={};t0=time.perf_counter()
    with tempfile.TemporaryDirectory() as d:
        records=DecisionRecords(Path(d)/'personal');hub=ConversationHub(records=records,release_candidate_parsers=compositional_registry(), clock=lambda:datetime(2026,12,21,12,tzinfo=UTC))
        app=FastAPI();app.include_router(router(hub,release=True))
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://offline.local') as cli:
            async def start(text):
                r=await cli.post(RELEASE_PREFIX+'/start',json={'question':text,'use_local_model':False});r.raise_for_status();return r.json()
            async def turn(v,text):
                r=await cli.post(RELEASE_PREFIX+'/turn',json={**binding(v),'text':text,'use_local_model':False});r.raise_for_status();return r.json()
            for c in fixtures:
                v=None; previous=None
                for n,(text,expected) in enumerate(zip(c['texts'],c['expected'],strict=True)):
                    try: v=await (start(text) if n==0 else turn(v,text)); native=native_summary(v); b=project(v,AS_OF);actual=[b['status'],b['value']];error=None
                    except Exception as e: native=None;b={'authority':'NONE','ledger_write':False};actual=['NOT_RUN',None];error=f'{type(e).__name__}: {e}'
                    rows.append({'id':c['id'],'turn':n,'text':text,'expected':expected,'actual':actual,'match':actual==expected,
                                 'native':native,'bridge':b,'execution_error':error,'unexpected_release':actual[0] not in ('OUTSIDE_FRAGMENT','WITHDRAWN','NOT_RUN') and expected[0] in ('OUTSIDE_FRAGMENT','WITHDRAWN'),
                                 'old_result_current':current(previous,v,AS_OF) if previous and v else None})
                    previous=b
            for id,texts,expected in [('native-budget',['预算100人民币，书费40人民币，车费50人民币，够吗'],'PASS'),('native-time',['可用一小时，阅读用四十到七十分钟，够吗','阅读改为八十分钟'],'FAIL'),('native-refund',['已付90人民币，退款30人民币，净支出多少'],60),('native-unknown',['预算80，书费40，够吗'],'UNKNOWN')]:
                v=await start(texts[0]);
                for text in texts[1:]: v=await turn(v,text)
                a=v['semantic']['trial']['answer'];controls.append({'id':id,'expected':expected,'actual':a,'match':a==expected,'bridge':project(v,AS_OF)['status']})
            v=await start(fixtures[0]['texts'][0]); initial=project(v,AS_OF)
            guard['current_before_revision']=current(initial,v,AS_OF)
            # Candidate proof tampering checks: server-owned current view only.
            a=copy.deepcopy(initial);a['authority']='FACT';guard['forged_receipt_denied']=not current(a,v,AS_OF)
            guard['as_of_change_invalidates']=not current(initial,v,'2026-12-22')
            v_other=await start(fixtures[0]['texts'][0]);guard['other_session_invalidates']=not current(initial,v_other,AS_OF)
            a=copy.deepcopy(v);a['semantic']['proposals']['nodes'][0]['fields'][0]['value']='999999';guard['proposal_tamper']=project(a,AS_OF)['status']=='OUTSIDE_FRAGMENT'
            a=copy.deepcopy(v);a['dialogue'][0]['text']+='还有未知负债';guard['raw_text_tamper']=project(a,AS_OF)['status']=='OUTSIDE_FRAGMENT'
            a=copy.deepcopy(v);a['semantic']['proposals']['nodes'].pop();guard['omitted_clause']=project(a,AS_OF)['status']=='OUTSIDE_FRAGMENT'
            a=copy.deepcopy(v);a['semantic']['proposals']['truncated']=True;guard['truncated_graph']=project(a,AS_OF)['status']=='OUTSIDE_FRAGMENT'
            a=copy.deepcopy(v);a['semantic']['blocking_obligations'].append({'hard':True,'source':'额外的未识别底线'});guard['unbound_hard_obligation']=project(a,AS_OF)['status']=='OUTSIDE_FRAGMENT'
            # Real host permission and revision guards, using actual validation & temporary storage.
            v2=await turn(v,fixtures[0]['texts'][1]);guard['revision_invalidates_old_result']=not current(initial,v2,AS_OF)
            guard['native_stale_revision']=denied(lambda:invoke(hub,'turn',{**binding(v),'text':'工具价格改成999元。'},release=True),(ValueError,KeyError))
            guard['native_wrong_session_instance']=denied(lambda:invoke(hub,'turn',{**binding(v2),'session_instance':v_other['session_instance'],'text':'工具价格改成999元。'},release=True),(ValueError,KeyError))
            guard['native_save_unauthorized']=denied(lambda:invoke(hub,'save',{**binding(v2),'epoch':'fictional-invalid-epoch','save_confirmed':True},release=True),(PermissionError,ValueError,KeyError))
            guard['no_record_storage_before_consent']=not records.root.exists()
            grant=records.grant();epoch=grant['epoch'] # explicit synthetic test consent only; no real authorization
            guard['native_save_without_confirmation']=denied(lambda:invoke(hub,'save',{**binding(v2),'epoch':epoch,'save_confirmed':False},release=True),(PermissionError,ValueError,KeyError))
            guard['native_save_unconfirmed_result']=denied(lambda:invoke(hub,'save',{**binding(v2),'epoch':epoch,'save_confirmed':True},release=True),(PermissionError,ValueError,KeyError))
            guard['no_record_rows_after_rejected_saves']=records.list(epoch)==[]
            rev=records.revoke(epoch);guard['synthetic_revocation']=rev['authorized'] is False and records.status()['authorized'] is False
            guard['native_revoked_epoch']=denied(lambda:records.list(epoch),(PermissionError,ValueError,KeyError))
            v3=await turn(v2,'撤回本次临时分析的授权。');guard['native_withdrawal_blocks_prior']=v3.get('temporary_analysis_withdrawn') is True and project(v3,AS_OF)['status']=='WITHDRAWN' and not current(project(v2,AS_OF),v3,AS_OF)
            guard['native_turn_after_withdrawal']=denied(lambda:invoke(hub,'turn',{**binding(v3),'text':'继续计算'},release=True),(PermissionError,ValueError,KeyError))
            knowledge=hub.status(current=True,release=True)['knowledge_network']
    out={'classification':'NATIVE_CG11_V9_ROUTER_PARTIAL_CHECKOUT_AUTHOR_PUBLIC_DEVELOPMENT;BRIDGE_RESEARCH_ONLY',
         'runtime':{'python':platform.python_version(),'fastapi':fastapi.__version__,'pydantic':pydantic.__version__,'httpx':httpx.__version__},
         'rows':rows,'native_controls':controls,'guards':guard,'knowledge_status':knowledge,
         'metrics':{'episodes':len(fixtures),'turns':len(rows),'correct_turns':sum(r['match'] for r in rows),'correct_episodes':sum(all(r['match'] for r in rows if r['id']==c['id']) for c in fixtures),
                    'unexpected_release':sum(r['unexpected_release'] for r in rows),'not_run':sum(r['actual'][0]=='NOT_RUN' for r in rows),
                    'native_controls_correct':sum(c['match'] for c in controls),'guard_count':len(guard),'guard_pass':sum(v if isinstance(v,bool) else v['blocked'] for v in guard.values()),
                    'elapsed_seconds':round(time.perf_counter()-t0,3)}}
    print(json.dumps(out,ensure_ascii=False,indent=2,default=str))

if __name__=='__main__': asyncio.run(main())
