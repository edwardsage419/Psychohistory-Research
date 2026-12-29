"""Opt-in use of a fresh ledger for a bounded current-period item description.
Reuses the old parser without fabricating a capacity utterance or broadening its task grammar.
"""
import re
from copy import deepcopy
from datetime import timedelta
from intent23 import PERIODS,parse_turn
from product23 import need,norm,hashval,clock,port
from product24 import period_end_caps
from workspace24 import FORM_SCOPE,FORM_ACTION,form_check,trial,preference,exact,val,DIM
from gateway22 import basis_check,remaining20
from resource30 import envelope,qualification

ACTION='确认这些均为新增事项，采用已登记资源及本次额外未登记必留量，确认币种与原文候选，仅只读试算'
NATIVE_ACTION='确认具体账户及时间窗口，仅只读试算列明新增事项'
PREFIX=re.compile(r'^(?:我)?(今天|本周|这周|本月|这个月)\s*')

def extract(turns):
    need(isinstance(turns,list) and 1<=len(turns)<=16 and all(isinstance(x,str) and 1<=len(x)<=2000 for x in turns),'bounded_source')
    m=PREFIX.match(turns[0]);need(m is not None,'current_period_must_be_explicit')
    s=dict(kind='plan',period=PERIODS[m[1]],cap={},mandatory={},tasks={},pending=[],revisions=[],feedback=None,authorize_preview=False,authorization_evidence=None)
    # Mask only the current-period prefix; original Unicode indices stay exact.
    text=' '*m.end()+turns[0][m.end():]
    for i,t in enumerate([text,*turns[1:]]):
        s=parse_turn(deepcopy(s),t,i)
        need(s['kind']=='plan' and not s['cap'],'declared_capacity_or_other_route_requires_standard_trial')
    need(1<=len(s['tasks'])<=6,'bounded_current_items')
    need(not s['pending'],'new_receipt_description_requires_separate_existing_flow_review')
    vals=list(s['mandatory'].values())+[x for vs in s['tasks'].values() for x in vs]
    cash={v['currency'] for v in vals if v['dimension']=='cash'}
    need(len(cash)<=1,'no_mixed_or_unresolved_currency_combination')
    dims=[k for k in DIM if any(('minutes' if v['dimension']=='minutes' else 'cash_minor')==k for v in vals)]
    f=dict(scope=FORM_SCOPE,source_hash=hashval(turns),period=s['period'],currency=next(iter(cash)) if cash else None,dimensions=dims,
           capacity={k:None for k in DIM},mandatory={k:None for k in DIM},items=[],pending_cash_minor=None)
    evidence=[]
    def use(v,path,dest,k):
        a,b=v['span'];need(turns[v['turn']][a:b]==v['surface'],'source_span_mismatch')
        need(dest[k] is None,'duplicate_candidate_role');dest[k]=val(v['amount'])
        evidence.append(dict(field=path,turn=v['turn'],span=[a,b],literal=v['surface'],amount=v['amount'],currency=v['currency']))
    def dim(v):return 'minutes' if v['dimension']=='minutes' else 'cash_minor'
    for v in s['mandatory'].values():use(v,['mandatory',dim(v)],f['mandatory'],dim(v))
    for i,(name,vs) in enumerate(s['tasks'].items(),1):
        # Stable local ID is scoped to source; check both ID and exact label against known task identities.
        k='new31:'+hashval([f['source_hash'],name])[:24]
        row=dict(id=k,label=name,cash_minor=None,minutes=None);f['items'].append(row)
        for v in vs:use(v,['items',k,dim(v)],row,dim(v))
    return norm(dict(form=f,evidence=evidence,period_evidence=dict(turn=0,span=[m.start(1),m.end(1)],literal=m[1])))

def clip_bound(s,p,period,now):
    need(p['new_work_bound'] is not None,'fresh_ledger_required')
    end=period_end_caps(now,p['offset'],period);need(end is not None,'explicit_current_period_required')
    b=port(s)['basis'];c=basis_check(b);held=remaining20(s)['held']
    finish=min(clock(b['through']),end);need(clock(b['as_of'])<finish,'empty_current_period_window')
    free=[]
    for i in c['free']:
        a=c['begin']+timedelta(minutes=i*c['step']);z=a+timedelta(minutes=c['step'])
        if a<clock(b['as_of']) or z>finish:continue
        if any(x['start'] is not None and a<clock(x['end']) and z>clock(x['start']) for x in held):continue
        free.append(i)
    # Monetary bound remains conservative over the full reported basis, even when it extends beyond the requested period.
    cap=dict(cash_minor=p['new_work_bound']['cash_minor'],minutes=min(p['new_work_bound']['minutes'],len(free)*c['step']))
    return dict(bound=cap,calculation_through=finish.isoformat(),requested_period_end=end.isoformat(),
                cash_horizon=p['through'],free_grid_count=len(free),whole_period_proven=False)

def packet(s,g,turns,now):
    raw=extract(turns);p=envelope(s,now);f=raw['form']
    need(p['new_work_bound'] is not None,'fresh_ledger_required')
    need(f['currency'] is None or f['currency']==p['currency'],'currency_mismatch_no_conversion')
    need(not {v for x in f['items'] for v in (x['id'],x['label'])}&set(p['actual_task_identity_conflicts']),'existing_task_identity_requires_reconciliation')
    scope=clip_bound(s,p,f['period'],now)
    for k in f['dimensions']:f['capacity'][k]=scope['bound'][k]
    # No currency invention: a missing source currency stays a candidate until explicit action.
    currency_candidate=p['currency'] if 'cash_minor' in f['dimensions'] else None
    z=norm(dict(generation=g,source_hash=hashval(turns),source=raw,resource=p,window=scope,currency_candidate=currency_candidate))
    question='这些是尚未承诺的新事项吗？请核对原文数值及本次额外未登记的必留资源。'
    return norm(dict(status='LIVE_INTAKE_DRAFT_ONLY',packet=z,packet_hash=hashval(z),question=question,record_write=False,
                     qualification='CANDIDATE_ONLY_CURRENT_SHORT_WINDOW_NOT_WHOLE_PERIOD'))

def confirmed(s,g,turns,now,packet_hash,extra,patches,action,preferences=None):
    need(action==ACTION,'explicit_scope_confirmation_required')
    a=packet(s,g,turns,now);need(a['packet_hash']==packet_hash,'source_or_resource_changed')
    z=a['packet'];f=deepcopy(z['source']['form']);exact(extra,'cash_minor minutes')
    dims=f['dimensions'];need(all(extra[k] is None for k in DIM if k not in dims),'unused_dimension_remains_unknown')
    for k in dims:
        # Any source mandatory amount is a candidate only for unrecorded mandatory resource.
        # Do not silently lower it or treat it as zero; correction requires a new source scope.
        x=val(extra[k]);v=f['mandatory'][k]
        need(v is None or (x is not None and x>=v),'source_mandatory_requires_confirmation_or_new_scope')
        f['mandatory'][k]=x
    if 'cash_minor' in dims:f['currency']=z['currency_candidate']
    need(isinstance(patches,list) and len(patches)<=12,'bounded_item_corrections')
    ids={x['id']:x for x in f['items']};seen=set()
    for p in patches:
        exact(p,'field value');k=p['field']
        need(isinstance(k,list) and len(k)==3 and k[0]=='items' and k[1] in ids and k[2] in dims,'only_item_amount_can_be_corrected')
        need(tuple(k) not in seen,'duplicate_item_correction');seen.add(tuple(k));ids[k[1]][k[2]]=val(p['value'])
    f=form_check(turns,f,FORM_ACTION);out=trial(turns,f,FORM_ACTION)
    out['preference']=preference(out['rows'],list(ids),preferences)
    if out['question'] is None:out['question']=out['preference'].get('question')
    # Preserve the original raw trial result in detail; surface status never implies broad insufficiency.
    return norm(dict(status='LIVE_INTAKE_COMPARISON_ONLY',generation=g,packet_hash=packet_hash,confirmed_form=f,
        comparison=out,window=z['window'],resource_hash=z['resource']['portfolio_hash'],basis_hash=z['resource']['basis_hash'],
        confirmation_evidence=dict(source=z['source']['evidence'],source_hash=z['source_hash'],explicit_item_corrections=patches,extra_mandatory=extra,action=action,currency=f['currency']),
        native_eligible=set(dims)==set(DIM) and all(f['mandatory'][d]==0 for d in DIM) and all(x[d] is not None for x in f['items'] for d in DIM),
        no_resource_mutation=True,question=out['question'],record_write=False,
        qualification='ONLY_LISTED_NEW_ITEMS_AGAINST_CONSERVATIVE_REPORTED_WINDOW'))
