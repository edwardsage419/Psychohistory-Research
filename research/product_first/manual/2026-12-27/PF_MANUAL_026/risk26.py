"""Typed source receipts, conditional risk analysis with existing PF25 goal solver. No facts or commitments."""
from copy import deepcopy
from itertools import product
from decision_history import need,norm,hashval,integer,label
from goal25 import validate,compare,solve,day,ACTION,DIMS,LIMIT
from workspace24 import exact
from methods26 import selected

RISK_ACTION='确认资料范围、来源和不确定性仅用于条件性决策试算'
SCENARIO_ACTION='确认所列情景是假设而非事实，不自动选择方案'
SWITCH_ACTION='确认仅改变这一字段，其余条件固定进行临界值试算'
PROFILE_SCOPE='EXPLICIT_OWNER_REPORTED_OR_ASSUMED_PARAMETER_BINDINGS'
BOX='DECLARED_RECTANGULAR_OUTER_BOUNDS'
POINT='NO_RECTANGULAR_ASSUMPTION'
F='FEASIBLE_UNDER_DECLARED_PERIOD_CAPS';I='INFEASIBLE';U='UNKNOWN'
def info(s,field,allow_metric=False):
    need(isinstance(field,list) and all(isinstance(x,str) for x in field),'typed_field_path')
    if len(field)==4 and field[0]=='periods' and field[2] in ('capacity','mandatory') and field[3] in DIMS:
        b=next((x for x in s['periods'] if x['id']==field[1]),None);need(b is not None,'period_identity')
        return b[field[2]],field[3],('capacity' if field[2]=='capacity' else 'required'),b['kind'],('minutes' if field[3]=='minutes' else 'minor:'+str(s['currency'] or 'unspecified'))
    if len(field)==3 and field[0]=='tasks' and field[2] in DIMS:
        b=next((x for x in s['tasks'] if x['id']==field[1]),None);need(b is not None,'task_identity')
        return b,field[2],'required','TASK_ESTIMATE',('minutes' if field[2]=='minutes' else 'minor:'+str(s['currency'] or 'unspecified'))
    if allow_metric and len(field)==3 and field[0]=='paths' and field[2]=='expected_value':
        b=next((x for x in s['paths'] if x['id']==field[1]),None);need(b is not None and b['tasks'],'path_estimate_identity')
        g=next(x for x in s['goals'] if x['id']==b['goal'])
        return b,'expected_value','estimate','PATH_ESTIMATE','metric:'+g['id']+':'+g['unit']
    raise ValueError('unsupported_or_unsafe_field')
def put(s,f,v,allow_metric=False):
    container,key,_,_,_=info(s,f,allow_metric);container[key]=v
def empty_profile(s):return dict(scope=PROFILE_SCOPE,scenario_hash=hashval(s),bindings=[])
def resolve(s,profile):
    validate(s);exact(profile,'scope scenario_hash bindings')
    need(profile['scope']==PROFILE_SCOPE and profile['scenario_hash']==hashval(s),'profile_scenario_scope')
    bs=profile['bindings'];need(isinstance(bs,list) and len(bs)<=30,'bounded_bindings')
    fields=set();identities=set();point=deepcopy(s);receipts=[];ranges={};unresolved=[]
    for b in bs:
        exact(b,'field entries')
        f=b['field'];_,_,role,period_kind,unit=info(s,f);key=tuple(f);need(key not in fields,'duplicate_field_binding');fields.add(key)
        entries=b['entries'];need(isinstance(entries,list) and len(entries)<=5,'bounded_receipts')
        current=[];source_rows=[]
        for e in entries:
            exact(e,'id kind state lo hi unit reported_on valid_until statement statement_hash')
            label(e['id']);need(e['id'] not in identities,'unique_evidence_identity');identities.add(e['id'])
            need(e['kind'] in ('USER_REPORTED','USER_ESTIMATE','USER_ASSUMPTION') and e['state'] in ('ACTIVE','WITHDRAWN'),'numerical_authority_not_supported')
            need(period_kind!='FUTURE_ASSUMPTION' or e['kind']=='USER_ASSUMPTION','future_period_only_assumption')
            need(e['unit']==unit,'evidence_unit_mismatch')
            integer(e['lo'],0,10**9);integer(e['hi'],e['lo'],10**9)
            reported,valid,now=day(e['reported_on']),day(e['valid_until']),day(s['as_of']);need(reported<=valid,'invalid_source_validity')
            need(isinstance(e['statement'],str) and 0<len(e['statement'])<=800 and hashval(e['statement'])==e['statement_hash'],'source_digest_mismatch')
            state='WITHDRAWN' if e['state']=='WITHDRAWN' else 'FUTURE_DATED' if reported>now else 'STALE' if valid<now else 'CURRENT_DECLARED'
            if state=='CURRENT_DECLARED':current.append((e['lo'],e['hi']))
            source_rows.append(dict(id=e['id'],kind=e['kind'],state=state,unit=unit,reported_on=e['reported_on'],valid_until=e['valid_until'],
                statement_hash=e['statement_hash'],lo=e['lo'],hi=e['hi']))
        if not current:status='NO_CURRENT_DECLARED_SOURCE'
        elif len(set(current))>1:status='CONFLICTING_DECLARATIONS'
        else:status='RESOLVED_DECLARED_RANGE'
        if status=='RESOLVED_DECLARED_RANGE':
            a,z=current[0];ranges[key]=(a,z)
            put(point,f,a if a==z else None)
        else:
            # Never fall back to old scenario value after an explicitly bound parameter becomes stale/conflicting.
            put(point,f,None);unresolved.append(dict(field=f,status=status))
        receipts.append(dict(field=f,status=status,role=role,unit=unit,sources=source_rows))
    # Missing fields without a declared binding remain visible as unresolved inputs as well.
    for b in point['periods']:
        for k in ('capacity','mandatory'):
            for d in DIMS:
                f=['periods',b['id'],k,d]
                if b[k][d] is None and tuple(f) not in fields:unresolved.append(dict(field=f,status='UNREPORTED_QUANTITY'))
    for t in point['tasks']:
        for d in DIMS:
            f=['tasks',t['id'],d]
            if t[d] is None and tuple(f) not in fields:unresolved.append(dict(field=f,status='UNREPORTED_QUANTITY'))
    validate(point)
    return point,ranges,unresolved,receipts
def risk(s,profile,action,model=POINT,limit=LIMIT):
    need(action==RISK_ACTION and model in (POINT,BOX),'explicit_risk_action_and_model')
    point,ranges,unresolved,receipts=resolve(s,profile)
    varying={k:v for k,v in ranges.items() if v[0]!=v[1]}
    if not varying or model==POINT:
        p=compare(point,ACTION,limit);rows=[]
        for x in p['rows']:
            status='POINT_FEASIBLE_CONDITIONAL' if x['status']==F else 'POINT_INFEASIBLE' if x['status']==I else 'UNKNOWN'
            rows.append(dict(paths=x['paths'],status=status,point=x))
        methods=['POINT_RESOURCE_FEASIBILITY']
        if varying:unresolved=unresolved+[dict(field=list(k),status='INTERVAL_REQUIRES_MODEL_OR_SCENARIO') for k in varying]
    else:
        best=deepcopy(point);worst=deepcopy(point)
        for k,(a,z) in ranges.items():
            _,_,role,_,_=info(s,list(k));put(best,list(k),z if role=='capacity' else a);put(worst,list(k),a if role=='capacity' else z)
        lo=compare(best,ACTION,limit);hi=compare(worst,ACTION,limit);by={tuple(x['paths']):x for x in hi['rows']};rows=[]
        for x in lo['rows']:
            y=by[tuple(x['paths'])]
            # Monotonicity: a worst-corner witness works for all points in box; best impossibility rules out all.
            status='ROBUST_FEASIBLE_OUTER_BOX' if y['status']==F else 'ROBUST_INFEASIBLE_OUTER_BOX' if x['status']==I else 'CONDITIONAL_WITHIN_OUTER_BOX' if x['status']==F and y['status']==I else 'UNKNOWN'
            need(not(y['status']==F and x['status']==I),'contradictory_monotonic_result')
            rows.append(dict(paths=x['paths'],status=status,best=x,worst=y,common_witness=y.get('witness') if status=='ROBUST_FEASIBLE_OUTER_BOX' else None))
        methods=['POINT_RESOURCE_FEASIBILITY','RECTANGULAR_MONOTONE_ROBUSTNESS']
    return norm(dict(status='RISK_COMPARISON_ONLY',scenario_hash=hashval(s),profile_hash=hashval(profile),model=model,methods=selected(methods),
                rows=rows,evidence=receipts,unresolved=unresolved,selected=None,probabilities=None,record_write=False))
def switching(s,profile,field,chosen,action,limit=LIMIT):
    need(action==SWITCH_ACTION,'explicit_one_factor_action')
    point,ranges,unresolved,receipts=resolve(s,profile);key=tuple(field);need(key in ranges,'documented_bound_required')
    a,z=ranges[key];need(a<z,'nontrivial_declared_range_required')
    _,_,role,_,unit=info(s,field)
    # Every other quantity has to be exact for this one-factor result.
    need(not unresolved and all(k==key or lo==hi for k,(lo,hi) in ranges.items()),'other_bound_values_not_fixed')
    all_values=[b[k][d] for b in point['periods'] for k in ('capacity','mandatory') for d in DIMS]+[x[k] for x in point['tasks'] for k in DIMS]
    need(sum(v is None for v in all_values)==1,'other_quantities_not_exact')
    checks=[]
    def evaluate(v):
        ss=deepcopy(point);put(ss,field,v);r=solve(ss,chosen,limit);checks.append(dict(value=v,status=r['status']))
        return r['status']
    sa,sz=evaluate(a),evaluate(z);status='UNKNOWN';threshold=None
    if sa in (F,I) and sz in (F,I):
        if sa==sz:status='NO_SWITCH_IN_DECLARED_RANGE'
        else:
            need((role=='capacity' and sa==I and sz==F) or (role=='required' and sa==F and sz==I),'unexpected_nonmonotone_switch')
            l,h=a,z;ok=True
            while h-l>1:
                mid=(l+h)//2;m=evaluate(mid)
                if m not in (F,I):ok=False;break
                if m==sa:l=mid
                else:h=mid
            if ok:status='MIN_FEASIBLE_CAPACITY' if role=='capacity' else 'MAX_FEASIBLE_REQUIREMENT';threshold=h if role=='capacity' else l
    return norm(dict(status=status,field=field,unit=unit,range=[a,z],threshold=threshold,checks=checks,paths=sorted(chosen),
        methods=selected(['ONE_FACTOR_INTEGER_SWITCH']),scenario_hash=hashval(s),profile_hash=hashval(profile),fixed_other_inputs=True,probabilities=None,record_write=False))
def scenarios(s,profile,definitions,action,preference=None,limit=LIMIT):
    need(action==SCENARIO_ACTION,'explicit_scenario_action_required')
    point,bounds,unresolved,receipts=resolve(s,profile)
    need(isinstance(definitions,list) and 1<=len(definitions)<=8,'bounded_scenarios')
    ids=set();rows=[]
    for q in definitions:
        exact(q,'id overrides statement statement_hash');label(q['id']);need(q['id'] not in ids,'unique_scenario_identity');ids.add(q['id'])
        need(isinstance(q['statement'],str) and 0<len(q['statement'])<=800 and hashval(q['statement'])==q['statement_hash'],'scenario_source_binding')
        ss=deepcopy(point);fs=set();need(isinstance(q['overrides'],list) and len(q['overrides'])<=30,'bounded_scenario_overrides')
        for x in q['overrides']:
            exact(x,'field value unit');f=x['field'];_,_,role,_,unit=info(ss,f,True);k=tuple(f)
            need(k not in fs and x['unit']==unit,'duplicate_or_incompatible_scenario_field');fs.add(k);integer(x['value'],0,10**9)
            if k in bounds:need(bounds[k][0]<=x['value']<=bounds[k][1],'scenario_override_outside_declared_binding_bounds')
            put(ss,f,x['value'],True)
        r=compare(ss,ACTION,limit);rows.append(dict(id=q['id'],statement_hash=q['statement_hash'],scenario_hash=hashval(ss),rows=r['rows']))
    result=dict(status='NOT_REQUESTED',selected=None)
    mids=['DISCRETE_SCENARIO_COMPARE']
    if preference is not None:
        mids.append('SINGLE_METRIC_MINIMAX_REGRET');result=regret(s,rows,preference)
    return norm(dict(status='SCENARIO_COMPARISON_ONLY',scenario_hash=hashval(s),profile_hash=hashval(profile),methods=selected(mids),
                scenarios=rows,regret=result,evidence=receipts,unresolved=unresolved,probabilities=None,selected=None,record_write=False))
def regret(s,rows,p):
    exact(p,'mode goal metric unit')
    gs=s['goals'];need(len(gs)==1 and p['mode']=='MAXIMIZE_DECLARED_GOAL_METRIC','explicit_single_user_metric_required')
    g=gs[0];need((p['goal'],p['metric'],p['unit'])==(g['id'],g['metric'],g['unit']),'regret_metric_scope_mismatch')
    table={};best={}
    for z in rows:
        feasible={}
        for x in z['rows']:
            if x['status']==U:return dict(status='UNKNOWN_FEASIBILITY_PREVENTS_REGRET',selected=None)
            if x['status']==F:
                val=x['forecast'][0]['stated_expected']
                if val is None:return dict(status='UNKNOWN_METRIC_PREVENTS_REGRET',selected=None)
                feasible[tuple(x['paths'])]=val
        if not feasible:return dict(status='NO_FEASIBLE_PATH_IN_SCENARIO',selected=None)
        table[z['id']]=feasible;best[z['id']]=max(feasible.values())
    common=set.intersection(*(set(t) for t in table.values()))
    if not common:return dict(status='NO_COMMON_FEASIBLE_PATH',selected=None)
    rr=[]
    for k in sorted(common):
        d={id:best[id]-t[k] for id,t in table.items()};rr.append(dict(paths=list(k),regret=d,max_regret=max(d.values())))
    minimum=min(x['max_regret'] for x in rr)
    return norm(dict(status='CONDITIONAL_MINIMAX_REGRET',metric=p['metric'],unit=p['unit'],rows=rr,conditional_candidates=[x['paths'] for x in rr if x['max_regret']==minimum],
        scope='FINITE_DECLARED_SCENARIOS_STATED_ESTIMATES_ONLY',selected=None))
