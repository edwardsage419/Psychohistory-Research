"""Freeze public fixtures then replay actual CG11 host, compare read-only proposals."""
from native_replay import *
from native_intent import analyze
from role_chart import propose
from collections import Counter
from hashlib import sha256
def verify(candidate,expected):
    r=candidate.get('resources',{})
    for d in ('cash','time'):
        if d in expected and r.get(d,{}).get('demand')!=expected[d]:return False
    if 'pending' in expected and candidate.get('pending_excluded')!=expected['pending']:return False
    if 'edges' in expected and len(candidate.get('dependencies',[]))!=expected['edges']:return False
    if 'delta_dim' in expected:
        h=candidate.get('revision_history',[])
        if len(h)!=1 or h[0]['dimension']!=expected['delta_dim'] or h[0]['unchanged_dimensions']!=[1-expected['delta_dim']]:return False
    if 'obs' in expected and [[o['subject'],o['dimension'],o['delta']] for o in candidate.get('observations',[])]!=expected['obs']:return False
    if expected.get('retrospective') and (candidate.get('prospectively_frozen') is not False or candidate.get('outcome')!='UNKNOWN'):return False
    return True
def main():
    root=Path(__file__).parent; variants=root/'variants.json'; old=root.parent.parent/'pf8/work/public_cases.json'
    original=json.loads(old.read_text())['cases'];new=json.loads(variants.read_text())['cases']
    missed={'R09':0,'R10':0,'P05':1,'P12':0,'F06':1,'F12':0}
    ex={'R09':{'cash':7500,'time':180},'R10':{'cash':12000,'time':180,'pending':4000},
        'P05':{'cash':10500,'time':240,'delta_dim':0},'P12':{'cash':10000,'time':240,'edges':2},
        'F06':{'obs':[['学习',0,500],['学习',1,60]]},'F12':{'obs':[['学习',1,60]],'retrospective':True}}
    wanted={'AGGREGATE_FEASIBLE':'CANDIDATE_FEASIBLE','INSUFFICIENT':'CANDIDATE_INSUFFICIENT','DESCRIPTIVE_FEEDBACK':'CANDIDATE_FEEDBACK'}
    rows=[];reg=[]
    with tempfile.TemporaryDirectory() as d:
        h=ConversationHub(records=DecisionRecords(Path(d)/'native'),release_candidate_parsers=compositional_registry(),clock=lambda:datetime(2026,12,21,12,tzinfo=UTC))
        for group,cases in [('old',original),('new',new)]:
            for c in cases:
                v=None
                for i,t in enumerate(c['turns']):
                    v=invoke(h,'start',dict(question=t,use_local_model=False),release=True) if i==0 else invoke(h,'turn',{**binding(v),'text':t,'use_local_model':False},release=True)
                    baseline=analyze(v)
                    # Diagnostic scoring only: fallback never replaces existing complete native result.
                    candidate=propose(v)
                    assert candidate['authority']=='NONE' and not any(candidate[k] for k in ('ledger_write','execution','handoff_eligible'))
                    if group=='old':
                        target=missed.get(c['id'])==i
                        expected=wanted.get(c['wanted'][i],'UNKNOWN')
                        compatible=expected==candidate['status']
                        reg.append(dict(id=c['id'],turn=i,baseline=baseline['status'],original_wanted=c['wanted'][i],proposal=candidate['status'],
                            targeted=target,compatible=compatible,reason=candidate.get('reason')))
                        if not target:continue
                        expectation=ex[c['id']]
                    else:
                        if i!=len(c['turns'])-1: continue
                        expected=c['wanted'];expectation=c['expected']
                    matched=candidate['status']==expected and verify(candidate,expectation)
                    rows.append(dict(group=group,id=c['id'],family=c.get('family'),turn=i,expected=expected,expected_fields=expectation,
                        baseline=baseline['status'],matched=matched,candidate=candidate))
    target=[r for r in rows if r['group']=='old'];new=[r for r in rows if r['group']=='new']
    summary=dict(classification='PUBLIC_DEVELOPMENT_ONLY',old_sha256=sha256(old.read_bytes()).hexdigest(),variant_sha256=sha256(variants.read_bytes()).hexdigest(),
        target_count=len(target),target_match=sum(r['matched'] for r in target),new_count=len(new),new_match=sum(r['matched'] for r in new),
        positive_count=sum(r['expected']!='UNKNOWN' for r in new),positive_match=sum(r['expected']!='UNKNOWN' and r['matched'] for r in new),
        negative_count=sum(r['expected']=='UNKNOWN' for r in new),negative_match=sum(r['expected']=='UNKNOWN' and r['matched'] for r in new),
        possible_new_false_proposals=[r['id'] for r in new if r['expected']=='UNKNOWN' and r['candidate']['status']!='UNKNOWN'],
        old_untargeted_unknown_proposals=[r for r in reg if not r['targeted'] and r['original_wanted'] in ('UNKNOWN','NEEDS_CLARIFICATION','WITHDRAWN','CONDITIONAL_INVARIANT') and r['proposal']!='UNKNOWN'],
        native_baseline_untouched=True,authority_or_write_violations=0,failures=[dict(id=r['id'],expected=r['expected'],actual=r['candidate']['status'],reason=r['candidate'].get('reason'),matched=r['matched']) for r in rows if not r['matched']])
    (root/'results.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2))
    (root/'old_regression.json').write_text(json.dumps(reg,ensure_ascii=False,indent=2))
    for group in ('old','new'):
        # Keep each full candidate receipt separately by family to permit remote readback.
        chosen=[r for r in rows if r['group']==group]
        for f in set(r['family'] for r in chosen):
            (root/f'receipts_{group}_{f or "targets"}.json').write_text(json.dumps([r for r in chosen if r['family']==f],ensure_ascii=False,indent=2))
    print(json.dumps(summary,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
