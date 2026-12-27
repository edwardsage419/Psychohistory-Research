"""Explicit scoped fallback and preference comparison. Read-only, no NLP claims or fact writes."""
from itertools import combinations
from copy import deepcopy
from intent23 import evaluate, BOUNDED, scalar, key
from decision_history import hashval, norm, need, integer, label

FORM_SCOPE='USER_CONFIRMED_COMPLETE_LISTED_HYPOTHETICAL_SCOPE'
FORM_ACTION='确认这些数值仅用于本次列明事项试算，未确认信息保持未知'
PREF_SCOPE='USER_DECLARED_ADDITIVE_COMMON_SCALE_CONDITIONAL_ONLY'
DIM=('cash_minor','minutes')
CURRENCIES={None,'CNY','TWD','USD','EUR','HKD','JPY','GBP','AUD','CAD','KRW'}
def exact(x,keys):
    need(isinstance(x,dict) and set(x)==set(keys.split()),'explicit_fields_required')
def val(x):
    if x is not None:integer(x,0,10**9)
    return x
def draft(turns):
    need(isinstance(turns,list) and 1<=len(turns)<=16 and all(isinstance(x,str) and 0<len(x)<=2000 for x in turns),'bounded_input')
    a=evaluate(turns);s=a.get('state') or a.get('last_valid_state')
    # Unassigned literal quantities may help the user fill a compact card; role, certainty and ownership remain unknown.
    pieces=[]
    for i,t in enumerate(turns):
        for m in BOUNDED.finditer(t):
            try:
                v=scalar(m,100)
                pieces.append(dict(turn=i,span=list(m.span()),literal=m[0],amount=v['amount'],dimension='minutes' if v['dimension'] else 'cash_minor',currency=v['currency'],role=None))
            except (ValueError,TypeError,KeyError,OverflowError):continue
    hints=None
    if s and s.get('kind')=='plan':
        def convert(vs):
            # These are candidates, not confirmed roles. Missing values stay unknown.
            out={k:None for k in DIM}
            for v in vs:
                k='minutes' if key(v)=='minutes' else 'cash_minor'
                if out[k] is not None:out[k]=None;continue
                out[k]=v['amount']
            return out
        cash={v['currency'] for v in list(s['cap'].values())+list(s['mandatory'].values())+[v for vs in s['tasks'].values() for v in vs] if v['dimension']=='cash'}
        hints=dict(period=s['period'],currency=next(iter(cash)) if len(cash)==1 else None,
                   capacity=convert(s['cap'].values()),mandatory=convert(s['mandatory'].values()),
                   items=[dict(id='task'+str(i+1),label=name,**convert(vs)) for i,(name,vs) in enumerate(s['tasks'].items())],
                   pending_cash_minor=None)
    return norm(dict(status='DRAFT_ONLY',source_hash=hashval(turns),language_status=a['status'],quantity_candidates=pieces,
        structured_hints=hints,question=a.get('question'),unparsed_requires_explicit_scope=True,record_write=False))
def form_check(turns,f,action):
    exact(f,'scope source_hash period currency dimensions capacity mandatory items pending_cash_minor')
    need(isinstance(f['dimensions'],list) and 1<=len(f['dimensions'])<=2 and len(set(f['dimensions']))==len(f['dimensions']) and set(f['dimensions'])<=set(DIM),'explicit_calculation_dimensions')
    need(action==FORM_ACTION and f['scope']==FORM_SCOPE,'explicit_scope_action_required')
    need(f['source_hash']==draft(turns)['source_hash'],'source_changed')
    need(f['period'] in ('本周','本月','今天','明确的当前试算窗口'),'bounded_current_period_required')
    need(f['currency'] in CURRENCIES,'single_explicit_currency_or_unknown_required')
    for k in ('capacity','mandatory'):
        exact(f[k],'cash_minor minutes')
        for d,v in f[k].items():
            val(v);need(d in f['dimensions'] or v is None,'unused_dimension_must_remain_unknown')
    val(f['pending_cash_minor'])
    need(isinstance(f['items'],list) and 1<=len(f['items'])<=6,'bounded_new_items')
    ids=set()
    for item in f['items']:
        exact(item,'id label cash_minor minutes')
        label(item['id']);label(item['label']);need(item['id'] not in ids,'unique_task_identity');ids.add(item['id'])
        for k in DIM:
            val(item[k]);need(k in f['dimensions'] or item[k] is None,'unused_dimension_must_remain_unknown')
    return norm(f)
def aggregate(f,chosen):
    chosen=set(chosen);sel=[x for x in f['items'] if x['id'] in chosen];out={}
    for k in f['dimensions']:
        vs=[f['mandatory'][k]]+[x[k] for x in sel];known=sum(x for x in vs if x is not None);missing=sum(x is None for x in vs)
        cap=f['capacity'][k]
        out[k]=dict(capacity=cap,known_required_lower=known,required=known if missing==0 else None,unknown_quantity_count=missing,
            known_shortfall_lower=None if cap is None else max(0,known-cap),shortfall=max(0,known-cap) if cap is not None and not missing else None)
    gap=any(x['known_shortfall_lower'] for x in out.values())
    unk=any(x['capacity'] is None or x['unknown_quantity_count'] for x in out.values())
    status='INSUFFICIENT' if gap else 'PARTIAL' if unk else 'FEASIBLE_FOR_LISTED_TOTALS'
    return dict(status=status,dimensions=out)
def trial(turns,f,action):
    f=form_check(turns,f,action);names=[x['id'] for x in f['items']];rows=[]
    for n in range(len(names)+1):
        for group in combinations(names,n):
            rows.append(dict(tasks=list(group),**aggregate(f,group)))
    full=rows[-1];fits=[x for x in rows if x['status']=='FEASIBLE_FOR_LISTED_TOTALS']
    maxfit=[x['tasks'] for x in fits if not any(set(x['tasks'])<set(y['tasks']) for y in fits)]
    need_one=None
    # One targeted question for incomplete current comparison, not a multi-question checklist.
    if full['status']=='PARTIAL':
        for k in f['dimensions']:
            u='资金' if k=='cash_minor' else '时间'
            if f['capacity'][k] is None:
                need_one=dict(field=['capacity',k],question='这个范围内实际可用的'+u+'总量是多少？');break
            if f['mandatory'][k] is None:
                need_one=dict(field=['mandatory',k],question='已经确定必须保留多少'+u+'？');break
            v=next((v for v in f['items'] if v[k] is None),None)
            if v:
                need_one=dict(field=['items',v['id'],k],question='“'+v['label']+'”需要多少'+u+'？');break
    return norm(dict(status=full['status'],dimensions=full['dimensions'],rows=rows,verified_feasible_maximal=maxfit,
        unresolved=[x['tasks'] for x in rows if x['status']=='PARTIAL'],pending_counted=False,currency=f['currency'],period=f['period'],
        packet_hash=hashval(f),source_hash=f['source_hash'],calculated_dimensions=f['dimensions'],scope=FORM_SCOPE,selected=None,calendar_verified=False,record_write=False,
        next_input=need_one,question=None if need_one is None else need_one['question']))
def scores(ids,preferences):
    exact(preferences,'scope metric tasks')
    need(preferences['scope']==PREF_SCOPE,'explicit_additive_assumption_required');label(preferences['metric'])
    need(isinstance(preferences['tasks'],dict) and set(preferences['tasks'])==set(ids),'exact_task_preference_coverage')
    for x in preferences['tasks'].values():
        exact(x,'benefit delay_loss')
        for y in x.values():
            need(isinstance(y,list) and len(y)==2,'bounded_preference_interval')
            integer(y[0],0,10000);integer(y[1],y[0],10000)
    return preferences['tasks']
def preference(rows,ids,preferences=None):
    """Pairwise exact interval contrasts cancel common task terms. No rank without explicit values."""
    # Convert normalized row to hashable selection; leave UNKNOWN alternatives visible.
    rows=[(tuple(sorted(r['tasks'])),r['status']) for r in rows]
    need(len({k for k,s in rows})==len(rows),'unique_option_sets')
    fits=[k for k,s in rows if s in ('FEASIBLE_FOR_LISTED_TOTALS','FEASIBLE')]
    unknown=[k for k,s in rows if s in ('PARTIAL','UNKNOWN','NOT_EVALUATED')]
    if preferences is None:
        maximal=[x for x in fits if not any(set(x)<set(y) for y in fits)]
        question='如果只能完成部分事项，推迟哪项的损失更大？' if len(maximal)>1 and not unknown else None
        return norm(dict(status='PREFERENCE_UNKNOWN',feasible=[list(x) for x in fits],unresolved=[list(x) for x in unknown],
          question=question,selected=None))
    prefs=scores(ids,preferences)
    def delta(a,b):
        left=set(a)-set(b);right=set(b)-set(a)
        # Utility is sum of benefits for selected minus loss of omitted.
        lo=sum(prefs[k]['benefit'][0]+prefs[k]['delay_loss'][0] for k in left)-sum(prefs[k]['benefit'][1]+prefs[k]['delay_loss'][1] for k in right)
        hi=sum(prefs[k]['benefit'][1]+prefs[k]['delay_loss'][1] for k in left)-sum(prefs[k]['benefit'][0]+prefs[k]['delay_loss'][0] for k in right)
        return [lo,hi]
    intervals=[dict(a=list(a),b=list(b),difference=delta(a,b)) for a in fits for b in fits if a!=b]
    robust=[list(a) for a in fits if all(delta(a,b)[0]>=0 for b in fits)]
    strict=[list(a) for a in fits if all(a==b or delta(a,b)[0]>0 for b in fits)]
    return norm(dict(status='CONDITIONAL_COMPARISON',metric=preferences['metric'],conditional_weak_best=robust,conditional_strict_best=strict,
        comparison_scope='CERTIFIED_FEASIBLE_ROWS_ONLY',global_best_proven=bool(robust) and not unknown,
        unresolved=[list(x) for x in unknown],pairwise=intervals,selected=None,record_write=False))
