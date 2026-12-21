"""Actual native v9 ASGI public author case replay, no production modification."""
import json,asyncio,tempfile,hashlib,time
from pathlib import Path
from native_replay import *
from cross_week import project,current
R=Path(__file__).parent
async def main():
    path=R/'cases.json';assert hashlib.sha256(path.read_bytes()).hexdigest()=='0ee5f1fc0ac3d26c514ab9de1208261e0d0f75c44ed78424fff1e6f636868fa1'
    cases=json.loads(path.read_text())['cases'];rows=[]
    with tempfile.TemporaryDirectory() as tmp:
        records=DecisionRecords(Path(tmp)/'private');hub=ConversationHub(records=records,release_candidate_parsers=compositional_registry(),clock=lambda:datetime(2026,12,21,12,tzinfo=UTC))
        app=FastAPI();app.include_router(router(hub,release=True))
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://offline.local') as client:
            for case in cases:
                v=None;previous=None
                for i,(text,expected) in enumerate(zip(case['texts'],case['expected'],strict=True)):
                    try:
                        response=await client.post(RELEASE_PREFIX+('/start' if i==0 else '/turn'),json={'question':text,'use_local_model':False} if i==0 else {**binding(v),'text':text,'use_local_model':False})
                        response.raise_for_status();v=response.json();actual=project(v,AS_OF);native=native_summary(v)
                        got={k:actual[k] for k in ('status','cash_slack','time_slack','maximal')};stale=current(previous,v,AS_OF) if previous else None;previous=actual;error=None
                        native['blockers']=v['semantic']['blocking_obligations']
                    except Exception as exc:actual={};got={'status':'NOT_RUN'};native=None;stale=None;error=repr(exc)
                    rows.append({'id':case['id'],'turn':i,'text':text,'expected':expected,'actual':got,'match':got==expected,'native':native,'research':actual,'stale_current':stale,'error':error})
            no_storage=not records.root.exists()
    metrics={'episodes':len(cases),'turns':len(rows),'matched_turns':sum(x['match'] for x in rows),'matched_episodes':sum(all(x['match'] for x in rows if x['id']==c['id']) for c in cases),'native_completed':sum(x['error'] is None for x in rows),'native_trial_unknown':sum(x['native'] is not None and x['native']['trial_answer']=='UNKNOWN' for x in rows),'native_full_analysis':sum(x['native'] is not None and x['native']['analysis'] is not None for x in rows),'false_feasible':sum(x['actual']['status']=='FEASIBLE' and x['expected']['status']!='FEASIBLE' for x in rows),'out_of_scope_release':sum(x['expected']['status']=='OUTSIDE_FRAGMENT' and x['actual']['status'] not in ('OUTSIDE_FRAGMENT','NOT_RUN') for x in rows),'stale_current':sum(x['stale_current'] is True for x in rows),'no_storage':no_storage}
    print(json.dumps({'classification':'NATIVE_V9_ROUTER_PLUS_RESEARCH_PUBLIC_DEVELOPMENT','metrics':metrics,'rows':rows},ensure_ascii=False,indent=2,default=str))
if __name__=='__main__':asyncio.run(main())
