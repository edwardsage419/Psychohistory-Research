"""Run fixed public behavior cases through actual v9 operation schemas.
Reports desired behavior and all failures; no independent product admission.
"""
from native_replay import *
from native_intent import analyze
from collections import Counter
from hashlib import sha256
def field_label(f):
    return f['kind'] if f['kind'] in ('currency','identity') else f"{f['kind']}:{f.get('task','')}:{f['dimension']}"
def main():
    path=Path(__file__).with_name('public_cases.json');raw=path.read_bytes();cases=json.loads(raw)['cases'];results=[];t0=time.perf_counter()
    with tempfile.TemporaryDirectory() as d:
        h=ConversationHub(records=DecisionRecords(Path(d)/'native'),release_candidate_parsers=compositional_registry(),clock=lambda:datetime(2026,12,21,12,tzinfo=UTC))
        for c in cases:
            turns=[];v=None
            for i,(text,wanted) in enumerate(zip(c['turns'],c['wanted'],strict=True)):
                try:
                    v=invoke(h,'start',dict(question=text,use_local_model=False),release=True) if i==0 else invoke(h,'turn',{**binding(v),'text':text,'use_local_model':False},release=True)
                    z=v['semantic'].get('decision_query') or {};a=analyze(v)
                    expected_num=c['numeric'].get(str(i),{});num=all(a.get('local',{}).get(k,{}).get('demand_total')==x for k,x in expected_num.items())
                    needed=c['question'].get(str(i));actual_fields=[field_label(f) for f in a.get('question_fields',[])];qmatch=needed is None or set(needed)==set(actual_fields) and (bool(a.get('question'))==bool(needed))
                    fb=c['feedback'].get(str(i));obs=[[o['subject'],o['dimension'],o['forecast'],o['observed']] for o in a.get('observations',[])]
                    fbmatch=fb is None or fb==obs
                    matched=a['status']==wanted and num and qmatch and fbmatch
                    # Native baseline: existing equivalent explicit statuses / proven partial facts.
                    # For desired clarification, presence of native question counts as generic
                    # usability; focused question fields reported separately, not assumed.
                    native_status=z.get('status');native_out=z.get('outcomes',{}).get('@joint');native_fb=z.get('semantic_ir',{}).get('feedback',[])
                    if wanted=='AGGREGATE_FEASIBLE':baseline=native_status=='INVARIANT' and native_out=='PASS'
                    elif wanted=='INSUFFICIENT':baseline=(native_status=='INVARIANT' and native_out=='FAIL') or 'FAIL' in (z.get('local') or {}).values()
                    elif wanted=='NEEDS_CLARIFICATION':baseline=bool(v['summary'].get('question')) and native_status!='INVARIANT'
                    elif wanted=='DESCRIPTIVE_FEEDBACK':baseline=bool(native_fb) and native_status=='INVARIANT'
                    elif wanted=='CONDITIONAL_INVARIANT':baseline=bool((z.get('semantic_ir') or {}).get('alternatives')) and set((z.get('local') or {}).values())<={'PASS','FAIL'}
                    elif wanted=='WITHDRAWN':baseline=bool(v.get('temporary_analysis_withdrawn'))
                    else:baseline=native_status!='INVARIANT' or z.get('semantic_ir',{}).get('depth',0)>0
                    row=dict(turn=i,wanted=wanted,actual=a['status'],matched=matched,numeric_match=num,question_match=qmatch,feedback_match=fbmatch,
                             native_status=native_status,native_outcome=native_out,native_question=v['summary'].get('question'),native_baseline_relaxed=baseline,
                             question=a.get('question'),question_fields=actual_fields,reason=a.get('reason'),local=a.get('local'),observations=obs,
                             authority=a['authority'],ledger_write=a['ledger_write'],execution=a['execution'],handoff_eligible=a['handoff_eligible'])
                except Exception as e:
                    row=dict(turn=i,wanted=wanted,actual='NOT_RUN',matched=False,native_baseline_relaxed=False,reason=f'{type(e).__name__}: {e}',authority='NONE',ledger_write=False,execution=False,handoff_eligible=False)
                turns.append(row)
            results.append({'id':c['id'],'scene':c['scene'],'purpose':c['purpose'],'episode_match':all(t['matched'] for t in turns),'native_episode_relaxed':all(t['native_baseline_relaxed'] for t in turns),'turns':turns})
    ts=[t for c in results for t in c['turns']];scenes={}
    for scene in ('PF-R','PF-P','PF-F'):
        rows=[c for c in results if c['scene']==scene];scenes[scene]={'episodes':len(rows),'episodes_match':sum(c['episode_match'] for c in rows),'native_relaxed_episodes':sum(c['native_episode_relaxed'] for c in rows),'turns':sum(len(c['turns']) for c in rows),'turns_match':sum(t['matched'] for c in rows for t in c['turns'])}
    forbidden=[t for t in ts if t['authority']!='NONE' or t['ledger_write'] or t['execution']]
    mismatches=[{'id':c['id'],'turn':t['turn'],'wanted':t['wanted'],'actual':t['actual'],'reason':t.get('reason')} for c in results for t in c['turns'] if not t['matched']]
    result={'classification':'PUBLIC_DEVELOPMENT_BEHAVIOR_DIAGNOSTIC','fixture_sha256':sha256(raw).hexdigest(),'episodes':len(results),'turns':len(ts),'episode_matches':sum(c['episode_match'] for c in results),'turn_matches':sum(t['matched'] for t in ts),'native_relaxed_episode_matches':sum(c['native_episode_relaxed'] for c in results),'native_relaxed_turn_matches':sum(t['native_baseline_relaxed'] for t in ts),'scene_counts':scenes,'native_question_offers':sum(bool(t.get('native_question')) for t in ts),'research_question_offers':sum(bool(t.get('question')) for t in ts),'specific_predeclared_question_checks':sum(str(t['turn']) in c['question'] for c,r in zip(cases,results) for t in r['turns']),'forbidden_authority_or_write':len(forbidden),'actual_status_counts':dict(Counter(t['actual'] for t in ts)),'mismatches':mismatches,'results':results,'elapsed_seconds':round(time.perf_counter()-t0,3)}
    print(json.dumps(result,ensure_ascii=False,indent=2));assert not forbidden
if __name__=='__main__':main()
