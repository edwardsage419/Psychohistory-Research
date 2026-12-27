"""Source-bound task form proposals; never fill unseen facts with zero."""
from copy import deepcopy
from intent23 import evaluate
from workspace24 import exact,FORM_SCOPE,FORM_ACTION,form_check,CURRENCIES,val
from decision_history import hashval,need,norm,integer
from goal25 import DIMS

ACTION='确认原文候选和本次更正仅用于列明事项试算，未知仍保留'
def propose(turns):
    a=evaluate(turns);s=a.get('state')
    if not s or s.get('kind')!='plan' or a['status'] not in ('INSUFFICIENT','FEASIBLE_FOR_REPORTED_RESOURCE_ONLY','PARTIAL'):
        return dict(status='PREFILL_UNAVAILABLE',reason='no_current_unambiguous_plan_state',record_write=False)
    need(len(s['tasks'])<=6 and s['period'] in ('今天','本周','本月'),'bounded_form_scope')
    considered=list(s['cap'].values())+list(s['mandatory'].values())+[v for vs in s['tasks'].values() for v in vs]
    cash={v['currency'] for v in considered if v['dimension']=='cash'}
    need(len(cash)<=1,'no_mixed_currency_prefill')
    dims=list(d for d in DIMS if any(('minutes' if v['dimension']=='minutes' else 'cash_minor')==d for v in considered))
    f=dict(scope=FORM_SCOPE,source_hash=hashval(turns),period=s['period'],currency=next(iter(cash)) if cash else None,dimensions=dims,
           capacity={d:None for d in DIMS},mandatory={d:None for d in DIMS},items=[],pending_cash_minor=None)
    evidence=[]
    def use(v,path,target,key):
        u,w=v['span'];need(turns[v['turn']][u:w]==v['surface'],'source_span_mismatch')
        need(target[key] is None,'duplicate_field_proposal');target[key]=val(v['amount'])
        evidence.append(dict(field=path,source=dict(turn=v['turn'],span=v['span'],literal=v['surface']),amount=v['amount'],currency=v['currency']))
    def dim(v):return 'minutes' if v['dimension']=='minutes' else 'cash_minor'
    for k,src in [('capacity','cap'),('mandatory','mandatory')]:
        for v in s[src].values():use(v,[k,dim(v)],f[k],dim(v))
    for i,(name,vs) in enumerate(s['tasks'].items()):
        item=dict(id='task'+str(i+1),label=name,**{d:None for d in DIMS});f['items'].append(item)
        for v in vs:use(v,['items',item['id'],dim(v)],item,dim(v))
    if len(s['pending'])==1 and s['pending'][0]['currency']==f['currency'] and 'cash_minor' in dims:
        use(s['pending'][0],['pending_cash_minor'],f,'pending_cash_minor')
    packet=norm(dict(form=f,evidence=evidence,source_hash=f['source_hash'],qualification='CANDIDATES_ONLY_MISSING_NEVER_ZERO'))
    missing=[[k,d] for k in ('capacity','mandatory') for d in dims if f[k][d] is None]+[['items',x['id'],d] for x in f['items'] for d in dims if x[d] is None]
    return norm(dict(status='RESOURCE_PREFILL_ONLY',packet=packet,packet_hash=hashval(packet),missing=missing,evidence_count=len(evidence),pending_counted=False,
                     question='这些原文候选是否符合本次试算范围？',record_write=False))

def apply(turns,packet,patches,action):
    need(action==ACTION and packet['source_hash']==hashval(turns),'explicit_current_source_confirmation')
    fresh=propose(turns);need(fresh['status']=='RESOURCE_PREFILL_ONLY' and fresh['packet']==packet,'prefill_packet_stale')
    need(isinstance(patches,list) and len(patches)<=32,'bounded_prefill_patches')
    f=deepcopy(packet['form']);seen=set();items={x['id']:x for x in f['items']}
    for x in patches:
        exact(x,'field value');p=x['field'];need(isinstance(p,list) and tuple(p) not in seen,'duplicate_prefill_patch');seen.add(tuple(p));v=x['value']
        if p==['currency']:
            need(v in CURRENCIES and 'cash_minor' in f['dimensions'],'currency_confirmation_required')
            # Cannot relabel explicitly stated currency or infer conversion.
            need(f['currency'] is None or v==f['currency'],'explicit_currency_change_requires_new_scope')
            f['currency']=v
        elif p==['pending_cash_minor']:f['pending_cash_minor']=val(v)
        elif len(p)==2 and p[0] in ('capacity','mandatory') and p[1] in f['dimensions']:f[p[0]][p[1]]=val(v)
        elif len(p)==3 and p[0]=='items' and p[1] in items and p[2] in f['dimensions']:items[p[1]][p[2]]=val(v)
        else:raise ValueError('explicit_candidate_quantities_only')
    return form_check(turns,f,FORM_ACTION)
