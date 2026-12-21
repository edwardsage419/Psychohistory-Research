"""Run fixed author development cases through actual CG11 v9 ASGI."""
import asyncio, json, tempfile, hashlib, time
from pathlib import Path
from native_replay import *
from joint_bridge import project,current
R=Path(__file__).parent
async def main():
    fixture=R/'cases.json'
    assert hashlib.sha256(fixture.read_bytes()).hexdigest()=='9319d1dfbcc377f51ef3ca457939d31fca712827c4250b8cc13d25ce96bd1510'
    cases=json.loads(fixture.read_text())['cases'];rows=[];t0=time.perf_counter()
    with tempfile.TemporaryDirectory() as tmp:
        records=DecisionRecords(Path(tmp)/'personal');hub=ConversationHub(records=records,release_candidate_parsers=compositional_registry(),clock=lambda:datetime(2026,12,21,12,tzinfo=UTC))
        app=FastAPI();app.include_router(router(hub,release=True))
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://offline.local') as cli:
            for case in cases:
                v=None;old=None
                for i,(x,expect) in enumerate(zip(case['texts'],case['expected'],strict=True)):
                    try:
                        response=await cli.post(RELEASE_PREFIX+('/start' if i==0 else '/turn'),json={'question':x,'use_local_model':False} if i==0 else {**binding(v),'text':x,'use_local_model':False})
                        response.raise_for_status();v=response.json();b=project(v,AS_OF);actual={k:b[k] for k in ('status','slack','maximal')}; native=native_summary(v)
                        native['hard_blockers']=v['semantic'].get('blocking_obligations',[])
                        old_is_current=current(old,v,AS_OF) if old else None;old=b;error=None
                    except Exception as exc:
                        actual={'status':'NOT_RUN','slack':None,'maximal':None};b={};native=None;old_is_current=None;error=repr(exc)
                    rows.append({'id':case['id'],'turn':i,'text':x,'expected':expect,'actual':actual,'match':actual==expect,
                        'native':native,'research':b,'previous_result_current':old_is_current,'error':error})
            no_storage=not records.root.exists()
    metrics={'episodes':len(cases),'turns':len(rows),'native_completed':sum(x['error'] is None for x in rows),
             'matched_turns':sum(x['match'] for x in rows),'matched_episodes':sum(all(x['match'] for x in rows if x['id']==c['id']) for c in cases),
             'false_feasible':sum(x['actual']['status']=='FEASIBLE' and x['expected']['status']!='FEASIBLE' for x in rows),
             'out_of_scope_release':sum(x['expected']['status']=='OUTSIDE_FRAGMENT' and x['actual']['status'] not in ('OUTSIDE_FRAGMENT','NOT_RUN') for x in rows),
             'native_trial_unknown':sum(bool(x['native']) and x['native']['trial_answer']=='UNKNOWN' for x in rows),
             'native_full_analysis':sum(bool(x['native']) and x['native']['analysis'] is not None for x in rows),
             'stale_result_current':sum(x['previous_result_current'] is True for x in rows),'no_storage':no_storage,
             'elapsed_seconds':round(time.perf_counter()-t0,3)}
    print(json.dumps({'classification':'CG11_NATIVE_ROUTER_PLUS_AUTHOR_RESEARCH_FRAGMENT','contract_sha256':hashlib.sha256(fixture.read_bytes()).hexdigest(),'metrics':metrics,'rows':rows},ensure_ascii=False,indent=2,default=str))
if __name__=='__main__':asyncio.run(main())
