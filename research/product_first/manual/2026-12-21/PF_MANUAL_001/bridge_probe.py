"""Quantity bridge audit: actual CG11 lexical candidates, manually annotated roles.
No full parser or fact authority. Supported here: ASCII nonnegative whole numbers,
hours/minutes and local unspecified yuan only. Same spelling never resolves currency.
"""
from hashlib import sha256
from dataclasses import replace
from pathlib import Path
import json
from psychohistory.decision_language import _lexical_candidates
from pf_contract import Anchor
from run_research import public_cases


def lex(text):
    return _lexical_candidates(text,sha256(text.encode()).hexdigest(),compose=True,qualify_unit_tails=True,extended_dimensions=True)


def qualify(anchor, candidates, expected, target_unit):
    if not anchor.valid() or type(expected) is not int or expected<0:
        return None
    found=[]
    for q in candidates:
        if q.get('kind')!='quantity' or q.get('authority')!='NONE': continue
        span=q['span']; a,b=span['start'],span['end']; ua=q.get('unit_anchor')
        if not ua: continue
        c,d=ua['span']['start'],ua['span']['end']
        if not(anchor.start<=a<b<=c<d<=anchor.end): continue
        token=anchor.text[a:b]; unit=anchor.text[c:d]
        if token!=q['source'] or unit!=ua['source'] or not token.isascii() or not token.isdigit() or str(int(token))!=q['value']: continue
        if unit=='元': normalized=int(token); dimension='yuan_local:public_case'; currency='UNKNOWN'
        elif unit=='人民币': normalized=int(token); dimension='CNY'; currency='CNY'
        elif unit=='小时': normalized=60*int(token); dimension='min'; currency=None
        elif unit=='分钟': normalized=int(token); dimension='min'; currency=None
        else: continue
        found.append({'number_span':[a,b],'unit_span':[c,d],'literal_unit':unit,'lexical_unit':q['unit'],'value':normalized,
                      'qualified_unit':dimension,'currency_identity':currency,'text_hash':anchor.text_hash,'authority':'NONE'})
    if len(found)!=1 or found[0]['value']!=expected or found[0]['qualified_unit']!=target_unit: return None
    return found[0]


if __name__=='__main__':
    _,r,r2,p,p2=public_cases(); raw={c['id']:c for c in json.loads(Path(__file__).with_name('public_cases.json').read_text())['cases']}
    accepted=[]
    for f in [*r.facts,r2.facts[3],*p.facts,p2.facts[0]]:
        row=qualify(f.anchor,lex(f.anchor.text),f.low,f.pool.unit)
        accepted.append({'id':f.id,'version':f.version,'manual_role':f.role,'proof':row})
    # Reaffirmation of previous commitment: audit value but do not append an extra demand.
    t=raw['PF-P1']['followup']['text']; a=Anchor.make(t,'3小时'); accepted.append({'id':'existing','version':0,'manual_role':'reaffirmation_only','proof':qualify(a,lex(t),180,'min')})
    for n in (6,4):
        t=raw['PF-F1']['text']; a=Anchor.make(t,f'{n}小时'); accepted.append({'id':'reported_plan' if n==6 else 'observation','version':0,'manual_role':'reported_plan' if n==6 else 'observation','proof':qualify(a,lex(t),n*60,'min')})
    a=r.facts[0].anchor; qs=lex(a.text)
    def reject(x): return x is None
    checks={'incorrect_amount':reject(qualify(a,qs,999,r.facts[0].pool.unit)),
            'unsupported_CNY_inference':reject(qualify(a,qs,1000,'CNY')),
            'tampered_raw_anchor':reject(qualify(replace(a,literal='1000美元'),qs,1000,r.facts[0].pool.unit)),
            'wrong_occurrence':reject(qualify(r.facts[1].anchor,qs,1000,r.facts[0].pool.unit)),
            'multi_quantity_anchor':reject(qualify(Anchor.make(a.text,a.text),qs,1000,r.facts[0].pool.unit)),
            'wrong_dimension':reject(qualify(a,qs,1000,'min'))}
    out={'scope':'actual_CG11_lexical_candidates_plus_manual_roles; research_release_authority_NONE','quantity_rows':accepted,
         'quantity_match_count':sum(x['proof'] is not None for x in accepted),'quantity_row_count':len(accepted),
         'implicit_CNY_candidate_count':sum(x['proof'] is not None and x['proof']['literal_unit']=='元' and x['proof']['lexical_unit']=='CNY' for x in accepted),
         'qualified_CNY_from_bare_yuan':sum(x['proof'] is not None and x['proof']['literal_unit']=='元' and x['proof']['qualified_unit']=='CNY' for x in accepted),
         'negative_checks':checks,'negative_pass':sum(checks.values())}
    print(json.dumps(out,ensure_ascii=False,indent=2))
    assert out['quantity_match_count']==len(accepted) and all(checks.values())
