"""Research proof for exact native VERIFY_PERIOD blocker, no host mutation.
The native pure blocker evaluator is invoked with verified scoped spans only to
test an integration seam. A production endpoint must validate atomically and
bind persisted confirmed resource facts before any actual blocker disposition.
"""
from pf_contract import digest
from cross_week import project
from bridge import require,Closed
from psychohistory.decision_semantics import blocking_obligations

def offer(view,as_of):
    r=project(view,as_of)
    if r['status'] not in ('FEASIBLE','INSUFFICIENT','UNKNOWN'):return {'status':'UNAVAILABLE','authority':'NONE','reason':r.get('reason')}
    bindings=r['obligation_bindings'];hard=[b for b in view['semantic']['blocking_obligations'] if b.get('hard')]
    if len(bindings)!=2 or len(hard)!=2 or {x['bucket'] for x in bindings}!={0,1}:return {'status':'UNAVAILABLE','authority':'NONE','reason':'complete_exact_obligation_coverage_required'}
    # Stable exact source identity, not text alone or a bare numeric threshold.
    ids=[digest(b) for b in bindings]
    body={'authority':'NONE','qualification':'RESEARCH_CONFIRMATION_OFFER_ONLY','session':view['session_instance'],'revision':view['revision'],'scope':r['periods'],'as_of':as_of,'snapshot':r['snapshot'],'dependency':r['dependency'],'items':[{'confirmation_id':i,**b} for i,b in zip(ids,bindings,strict=True)]}
    return {**body,'status':'RESEARCH_CONFIRMATION_REQUIRED','offer_sha256':digest(body)}

def accept(view,as_of,offer_sha256,item_ids,confirmed):
    base={'authority':'NONE','ledger_write':False,'native_fact_release':False,'native_host_mutated':False,'status':'REJECT'}
    try:
        require(confirmed is True,'explicit_confirmation_required')
        expected=offer(view,as_of)
        require(expected['status']=='RESEARCH_CONFIRMATION_REQUIRED' and expected['offer_sha256']==offer_sha256,'stale_or_invalid_offer')
        ids=[x['confirmation_id'] for x in expected['items']]
        require(len(item_ids)==len(set(item_ids))==len(ids) and set(item_ids)==set(ids),'partial_or_foreign_confirmation')
        sem=view['semantic'];turns=sem['turns'];claims=view['claims'];options=view['options']
        before=blocking_obligations(turns,claims,options)
        hard_before=[x for x in before if x.get('hard')]
        require(hard_before==[x for x in sem['blocking_obligations'] if x.get('hard')],'native_evaluator_baseline_disagrees')
        spans={}
        for x in expected['items']:
            t=[y for y in turns if y['raw_turn']['revision']==x['raw_revision'] and y['raw_turn']['raw_sha256']==x['raw_sha256']]
            require(len(t)==1 and len([b for b in t[0]['obligations'] if b.get('id')==x['blocker_id'] and b['span']==x['span'] and b['source']==x['source']])==1,'raw_obligation_anchor_mismatch')
            spans.setdefault(x['raw_revision'],[]).append(x['span'])
        r=project(view,as_of)
        # Require actual committed resource evidence in matching bucket and source.
        for x in expected['items']:
            p=[p for p in r['proof'] if p['role']=='committed' and p['id']==f"time_commit:{x['bucket']}" and p['raw_sha256']==x['raw_sha256'] and p['source_node']==x['source_node'] and p['number']==x['minutes'] and p['period']==x['period']]
            require(len(p)==1,'resource_binding_not_exact')
        after=blocking_obligations(turns,claims,options,scoped_spans=spans)
        expected_ids={x['blocker_id'] for x in expected['items']}
        require(len(hard_before)==len(expected_ids) and {x['id'] for x in hard_before}==expected_ids and after==[x for x in before if x['id'] not in expected_ids],'unexpected_obligation_disposition')
        return {**base,'status':'RESEARCH_MAPPING_VERIFIED','native_before':before,'pure_native_after':after,'verified_bindings':expected['items'],'mapped_snapshot':r['snapshot'],'native_host_still_requires_supported_confirmation_path':True,
                'qualification':'PURE_FUNCTION_SEAM_ONLY_NO_NATIVE_CONFIRMATION'}
    except (Closed,ValueError,TypeError,KeyError,IndexError) as e:return {**base,'reason':str(e)}
