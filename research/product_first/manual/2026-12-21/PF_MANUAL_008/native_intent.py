"""Research read-only consumer of actual server-owned CG11 cg07/cg08 IR.
No new sentence grammar; reuse the native compiler, replay and source obligations.
Neither verified provenance nor mathematical feasibility is a write permission.
"""
from collections import defaultdict
from fractions import Fraction
from hashlib import sha256
from copy import deepcopy
from canonical_plan import digest,need,Blocked,integer
from psychohistory.decision_query import RawTurn,replay,_digest
from psychohistory.semantic_compiler import BOUNDED,scalar

SEP=set('，。；！？,;!?\n \t\r')
DIMS=('cash','time')
def base(status,reason=None):
    return {'status':status,'reason':reason,'authority':'NONE','execution':False,'ledger_write':False,
            'schedule_authorized':False,'question':None,'question_fields':[],'local':{},'handoff_eligible':False}

def verify(view):
    need(not view.get('temporary_analysis_withdrawn'),'trial_withdrawn')
    sem=view['semantic'];z=sem.get('decision_query');need(isinstance(z,dict),'no_native_joint_query')
    ir=z.get('semantic_ir',{});need(z['version']=='1.4.0' and ir.get('version')=='cg07/1' and ir.get('query')=='@joint','unsupported_native_ir')
    need(z['scope']=='HYPOTHETICAL' and z['authority']==ir['authority']=='NONE','unexpected_authority')
    texts=[x['text'] for x in view['dialogue'] if x['role']=='user'];sources=ir['sources'];turns=sem['turns']
    need(len(texts)==len(sources)==len(turns) and 1<=len(texts)<=12,'source_count')
    raw=[]
    for i,(text,source,turn) in enumerate(zip(texts,sources,turns,strict=True)):
        need(source==turn['raw_turn'] and source['raw_sha256']==sha256(text.encode()).hexdigest() and
             source['session_instance']==view['session_instance'] and source['turn_index']==i,'native_raw_source_mismatch')
        raw.append(RawTurn(text,source['session_instance'],source['revision'],i,source['authority_generation']))
    need(sources[-1]['revision']==view['revision'],'latest_revision_mismatch')
    # Baseline recomputation, no frontend-provided result is enough.
    check=replay(raw,revision=view['revision'],model_diagnostics=False)
    need(_digest(check)==_digest(z),'native_replay_mismatch')
    need(not sem.get('blocking_obligations'),'native_hard_obligation_requires_separate_review')
    need(not view.get('analysis') and not any(c.get('confirmed_at') or c.get('withdrawn_at') for c in view['claims']),'nontrial_native_state')
    return z,ir,{s['revision']:(t,s) for t,s in zip(texts,sources)}

def source_events(ir,raw):
    events=ir['events'];need([e['id'] for e in events]==list(range(len(events))),'event_identity')
    by_rev=defaultdict(list)
    for e in events:
        need(e['revision'] in raw and e.get('depth')==0,'out_of_scope_event')
        text,_=raw[e['revision']];a,b=e['span']
        need(type(a) is int and type(b) is int and 0<=a<b<=len(text) and text[a:b]==e['text'],'event_span')
        by_rev[e['revision']].append((a,b))
    for rev,(text,s) in raw.items():
        upto=0
        for a,b in sorted(by_rev.get(rev,[])):
            need(a>=upto and all(c in SEP for c in text[upto:a]),'unconsumed_or_overlapping_source')
            upto=b
        # Explicit native query confirmation may be skipped by event compiler:
        # it conveys no resource facts. Otherwise every character must be covered.
        need(all(c in SEP for c in text[upto:]) or (upto==0 and text=='只按这些条件试算'),'unconsumed_source_tail')
    return events

def quantity_value(q,frame):
    d=q['dimension'];need(d in (0,1) and type(d) is int,'invalid_dimension')
    if q['amount'] is None:return None
    need(q.get('qualifier') is None and q.get('lower')==q.get('upper') and q['lower'] is not None,'nonexact_quantity')
    n=Fraction(q['lower']);need(n>=0,'negative_quantity')
    if d==1:
        factors={'分钟':Fraction(1),'小时':Fraction(60),'个小时':Fraction(60),'秒':Fraction(1,60)}
        need(q['unit'] in factors and q['scale']==1,'time_unit')
        v=n*factors[q['unit']]
    else:
        scale=frame.get('money_scale',1)
        need(scale in (1,100) and q['scale']==scale,'cash_scale')
        v=n*scale
        need(q.get('currency') in (None,frame['currency']) or frame['currency']=='UNKNOWN','cash_currency_mismatch')
    need(v.denominator==1 and q['amount']==int(v) and type(q['amount']) is int,'quantity_recompute_mismatch')
    return int(v)

def replay_bindings(ir,raw,events):
    cg=ir['cg08'];need(cg.get('complete') is True and cg.get('authority')=='NONE' and set(cg.get('unresolved_roles',[]))<={'unknown'},'native_obligations_unclosed')
    need(ir.get('unexplored_from') is None and ir.get('depth')==0 and ir.get('qualification') in ('trial','unconfirmed'),'scenario_or_truncation')
    flat=[{**q,'event':e['id']} for e in events for q in e.get('bindings',[])]
    obligations=cg['obligations'];by_event=defaultdict(list)
    for o in obligations:
        eid=o['event'];need(type(eid) is int and 0<=eid<len(events),'obligation_event_reference')
        e=events[eid]
        if o['state']!='bound':
            unknown=[q for q in e.get('bindings',[]) if q['amount'] is None and q['surface']==o['surface'] and q['subject'] in o['owners']]
            need(o['state']=='retained' and o['role']=='unknown' and len(unknown)==1,'unbound_obligation')
        text,_=raw[e['revision']];a,b=o['span'];lo,hi=e['span']
        need(lo<=a<b<=hi and text[a:b]==o['surface'],'obligation_source_mismatch')
        by_event[eid].append(o)
    values={};active={};history={};edges=[];observations=[];declared=[]
    for e in events:
        eid=e['id'];kind=e['kind']
        need(not e.get('blocked') and kind in ('trial','query','declaration','更正','withdrawal','reference_confirmation','observation'),'unsupported_event_kind')
        need(any(o['role']=='fact' for o in by_event[eid]),'event_fact_obligation_absent')
        if kind=='withdrawal':
            old=e.get('withdraws');need(old in history and history[old]['kind']=='correction','unknown_withdrawal_target')
            h=history.pop(old)
            need(all(active[k]['event']==old for k,_ in h['prior']),'stale_withdrawal_target')
            for k,prior in h['prior']:
                active[k]=prior;values[k]=prior['value']
            continue
        if kind=='declaration':
            need(e.get('currency')=='CNY' or isinstance(e.get('currency'),str),'currency_declaration')
            declared.append(e['currency']);continue
        if kind=='reference_confirmation':
            target=e.get('target');need(type(target) is int and target<eid and events[target].get('confirmed_by')==e['revision'],'reference_confirmation_mismatch');continue
        if e.get('predicate') is not None:
            need(e['predicate']=='depends' and kind=='trial' and len(e['args'])==2,'unsupported_relation')
            pair=list(e['args']);need(pair not in edges,'duplicate_relation');edges.append(pair);continue
        if kind=='query':
            need(not e.get('bindings'),'query_contains_binding');continue
        prior=[]
        for q in e.get('bindings',[]):
            d=q['dimension'];subject=q['subject'];k=(subject,d)
            need(q['attribute']==(('预算','时间') if subject=='@pool' else ('费用','耗时'))[d],'role_mismatch')
            v=quantity_value(q,ir['frame'])
            # Exact source receipt must carry both numeric meaning and owner.
            hits=[o for o in by_event[eid] if o['role']=='quantity' and o['surface']==q['surface'] and subject in o['owners']]
            own=[o for o in by_event[eid] if o['role']=='ownership' and o['surface']==q['surface'] and subject in o['owners']]
            need(len(hits)==1 and any(o['span']==hits[0]['span'] for o in own),'quantity_receipt_not_unique')
            _,src=raw[e['revision']]
            r={'event':eid,'revision':e['revision'],'span':hits[0]['span'],'literal':q['surface'],'value':v,'unit':q['unit'],'currency':q.get('currency'),'raw_sha256':src['raw_sha256']}
            old=active.get(k)
            need(q.get('previous')==(old['event'] if old else None) and q.get('before')==(old['value'] if old else None),'binding_lineage_mismatch')
            if kind=='observation':
                need(old is not None and old['value'] is not None and v is not None and subject!='@pool','observation_without_forecast')
                observations.append({'subject':subject,'dimension':d,'forecast':old['value'],'observed':v,'error':v-old['value'],'reference':old['event'],'observation':eid,'receipt':r})
                continue
            if kind=='更正':
                need(old is not None and q.get('previous_revision')==old['revision'],'correction_source_mismatch');prior.append((k,old))
            else:need(old is None,'duplicate_active_field')
            active[k]=r;values[k]=v
        if prior:history[eid]={'kind':'correction','prior':prior}
    expected_active=[q for q in flat if (q['subject'],q['dimension']) in active and active[(q['subject'],q['dimension'])]['event']==q['event']]
    need(sorted(map(digest,expected_active))==sorted(map(digest,cg['bindings'])),'native_binding_list_mismatch')
    frame=ir['frame']
    need(frame['period']=='本周' and frame.get('money_scale',1) in (1,100),'unsupported_period_or_scale')
    need(all(x==frame['currency'] for x in declared),'currency_declaration_conflict')
    if any(k[1]==0 and a['currency'] is None for k,a in active.items()) and frame['currency']!='UNKNOWN':
        need(bool(declared),'implicit_currency_inheritance_unconfirmed')
    needs={k for k in values if k[0]!='@pool'};names={k[0] for k in needs}
    need(names==set(frame['costs']) and [values.get(('@pool',i)) for i in (0,1)]==frame['limits'],'frame_pool_mismatch')
    need(all([values.get((name,i)) for i in (0,1)]==pair for name,pair in frame['costs'].items()),'frame_task_mismatch')
    need(sorted(edges)==sorted(frame['edges']) and all(a in names and b in names for a,b in edges),'dependency_mismatch')
    # Confirm a DAG independently of native derivation.
    visiting=set();seen=set()
    def visit(n):
        need(n not in visiting,'dependency_cycle')
        if n in seen:return
        visiting.add(n)
        for a,b in edges:
            if a==n:visit(b)
        visiting.remove(n);seen.add(n)
    for n in names:visit(n)
    expect=[(x['subject'],0 if x['field']=='费用' else 1,x['original'],x['observed'],x['error'],x['reference'],x['observation']) for x in ir['feedback']]
    need(expect==[(x['subject'],x['dimension'],x['forecast'],x['observed'],x['error'],x['reference'],x['observation']) for x in observations],'observation_recompute_mismatch')
    return active,observations

def local_rows(frame):
    rows={};missing=[]
    for i,label in enumerate(DIMS):
        cap=frame['limits'][i]
        demands={n:v[i] for n,v in frame['costs'].items()}
        known=sum(x for x in demands.values() if x is not None);unknown=[n for n,x in demands.items() if x is None]
        unit_known=i==1 or frame['currency']!='UNKNOWN'
        if cap is None:missing.append({'kind':'capacity','dimension':label})
        missing.extend({'kind':'demand','dimension':label,'task':n} for n in unknown)
        if i==0 and not unit_known:
            missing.append({'kind':'currency','dimension':'cash'});status='UNKNOWN'
        elif cap is None:status='UNKNOWN'
        elif known>cap:status='FAIL'
        elif unknown:status='UNKNOWN'
        else:status='PASS'
        rows[label]={'status':status,'limit':cap,'known_lower_demand':known,'demand_total':None if unknown else known,'unknown_tasks':unknown,
                     'deficit_lower':max(0,known-cap) if cap is not None and unit_known else None,
                     'slack':cap-known if cap is not None and not unknown and unit_known else None,
                     'unit':'min' if i else frame['currency'],'scale':1 if i else frame.get('money_scale',1)}
    return rows,missing

def question_text(fields):
    parts=[]
    for f in fields:
        k,d=f['kind'],f['dimension'];units='时间' if d=='time' else '金额'
        if k=='currency':parts.append('这些金额的共同币种')
        elif k=='capacity':parts.append('本周可用'+units)
        else:parts.append(f["task"]+'所需'+units)
    return '请补充：'+'、'.join(parts)+'。' if parts else None

def ambiguous(ir,raw,events,z):
    # Candidate-invariant local arithmetic only. No task picked; no handoff.
    need(ir.get('issues')==['identity'] and isinstance(ir.get('alternatives'),list) and ir['alternatives'],'not_a_complete_finite_ambiguity')
    e=events[-1];frame=ir['frame'];alts=ir['alternatives'];names=set(frame['costs'])
    need(e.get('kind')=='更正' and e.get('blocked')=='identity' and set(e['referents'])==names and len(alts)==len(names) and {a['subject'] for a in alts}==names,'ambiguous_referent_incomplete')
    ms=list(BOUNDED.finditer(e['text']));need(len(ms)==1,'ambiguous_edit_quantity')
    q=scalar(ms[0],frame.get('money_scale',1));v=q['amount'];d=q['dimension'];need(v is not None and (d==1 or q['currency']==frame['currency']),'ambiguous_edit_unit')
    out=[]
    for a in alts:
        costs=deepcopy(frame['costs']);costs[a['subject']][d]=v
        need(all(x is not None for pair in costs.values() for x in pair) and all(x is not None for x in frame['limits']),'missing_candidate_value')
        totals=[sum(x[i] for x in costs.values()) for i in (0,1)];deficit=[max(0,t-c) for t,c in zip(totals,frame['limits'])]
        need(totals==a['totals'] and deficit==a['deficit'],'candidate_arithmetic_mismatch')
        out.append({'subject':a['subject'],'totals':totals,'deficit':deficit,'joint':'FAIL' if any(deficit) else 'PASS'})
    outcomes={a['joint'] for a in out};same=next(iter(outcomes)) if len(outcomes)==1 else None
    qtext='你指的是'+ '、'.join(sorted(names))+'中的哪一项？'
    return {**base('CONDITIONAL_INVARIANT' if same else 'NEEDS_CLARIFICATION','task_identity_unresolved'),
            'candidate_outcomes':out,'conditional_joint':same,'question':None if same else qtext,
            'question_fields':[] if same else [{'kind':'identity','candidates':sorted(names)}],
            'required_before_action':qtext,'qualification':'ENUMERATED_CANDIDATES_ONLY'}

def analyze(view):
    try:
        z,ir,raw=verify(view);events=source_events(ir,raw)
        b={'session_instance':view['session_instance'],'revision':view['revision'],'native_binding':z['binding_sha256'],'sources':ir['sources']}
        if ir.get('issues')==['identity'] and ir.get('alternatives'):
            return {**ambiguous(ir,raw,events,z),'source_binding':b,'source_binding_sha256':digest(b)}
        need(set(ir.get('issues',[]))<={'missing','currency','quantity'},'unclosed_native_semantics')
        need(not z.get('worlds'),'hypothetical_branch_unresolved')
        active,observations=replay_bindings(ir,raw,events);frame=ir['frame'];rows,missing=local_rows(frame)
        status='INSUFFICIENT' if any(x['status']=='FAIL' for x in rows.values()) else 'AGGREGATE_FEASIBLE' if all(x['status']=='PASS' for x in rows.values()) else 'NEEDS_CLARIFICATION'
        qfields=missing if status=='NEEDS_CLARIFICATION' else []
        if z['status']=='INVARIANT':
            need(z['outcomes']['@joint']==('PASS' if status=='AGGREGATE_FEASIBLE' else 'FAIL' if status=='INSUFFICIENT' else 'UNKNOWN'),'native_aggregate_mismatch')
        if observations:
            # Native observation is a descriptive trial; not proof of payment/completion.
            status='DESCRIPTIVE_FEEDBACK';qfields=[]
        elif z['status']!='INVARIANT' and status=='AGGREGATE_FEASIBLE':
            return base('UNKNOWN','native_trial_not_closed')
        receipts=[{'subject':k[0],'dimension':DIMS[k[1]],**a} for k,a in sorted(active.items())]
        return {**base(status),'local':rows,'question':question_text(qfields),'question_fields':qfields,'unresolved_fields':missing,
                'frame':frame,'quantity_receipts':receipts,'observations':observations,'source_binding':b,'source_binding_sha256':digest(b),
                'handoff_eligible':status=='AGGREGATE_FEASIBLE' and z['status']=='INVARIANT' and frame['currency']=='CNY' and not missing,
                'qualification':'AGGREGATE_ONLY_NO_DAY_SCHEDULE_NO_SAVE'}
    except (Blocked,ValueError,TypeError,KeyError,IndexError,ArithmeticError) as e:
        status='WITHDRAWN' if view.get('temporary_analysis_withdrawn') else 'UNKNOWN'
        return {**base(status,str(e)),'question':(view.get('summary') or {}).get('question') if status!='WITHDRAWN' else None}
