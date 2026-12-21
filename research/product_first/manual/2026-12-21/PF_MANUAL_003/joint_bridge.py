"""PF3: research only; consume server-owned CG11 semantic views, reuse PF1/2.
Single explicit common week; exact cash + duration, aggregate capacity only.
Every candidate is read-only; no production fact release or record write.
"""
import re
from dataclasses import asdict, replace
from datetime import date,timedelta
from bridge import (Q,LABEL,Closed,require,label,quantities,one,typed_scope,
                    native_hard_conflicts,project as prior_project)
from pf_contract import Pool,Fact,Snapshot,evaluate,compare,digest

q=re.escape(Q)
def match(s,p): return re.fullmatch(p,s)
def empty(status,reason=None):
    return {'status':status,'slack':None,'maximal':None,'authority':'NONE',
            'native_fact_release':False,'ledger_write':False,'execution':False,
            'reason':reason,'question':None}
def eligibility(view):
    sem=view['semantic']
    require(sem.get('trial',{}).get('authority')=='NONE' and not sem.get('decision_query')
            and view.get('analysis') is None and not any(c.get('confirmed_at') or c.get('withdrawn_at') for c in view['claims']),
            'native_readonly_eligibility')
def qualified_label(s):
    # bounded names: forbid relation/quantifier/polarity/scope markers from being swallowed
    name=label(s)
    require(not any(x in name for x in ('需要','未知','完成后','之前','之后','以外','条件','本周','本月','在','同时','分别','不得','不能','至少','最多','只','每','已经','实际','一共','总','加上','包括','其他','本人','朋友','同事','预计','想','先','再','仍','可','可能','从','到','仅','不','会','能','须','如果','除','但','才','未','把','让','给')),'entity_not_atomic')
    return name
def proof(c,a,id,role):
    return {'id':id,'role':role,'turn':c.turn,'source_node':c.node_id,'clause_span':[c.anchor.start,c.anchor.end],
            'quantity_span':[a.start,a.end] if a else None,'number':a.low if a else None,
            'qualified_unit':a.unit if a else 'min','raw_sha256':c.anchor.text_hash,
            'literal_unit':a.literal_unit if a else None}

def joint(clauses,view,as_of):
    first=clauses[0];fixed={};demands=[];pending=None; query=False; anchors=[]; receipts=[]; old_new=[]
    def addslot(key,c):
        require(key not in fixed,'duplicate_role');fixed[key]=c
    for c in first:
        s=c.shape
        if s==f'本周我有{Q}可支配现金': addslot('opening',c)
        elif s==f'本周只有{Q}': addslot('capacity',c)
        elif s==f'已经确定有{Q}必要支出': addslot('cash_commit',c)
        elif s==f'必须保留{Q}处理已有任务': addslot('time_commit',c)
        elif s==f'还有{Q}退款没到账':
            require(pending is None,'multiple_pending_receipts');pending=c
        elif s=='能否同时完成':
            require(not query,'duplicate_query');query=True
        else:
            m=match(s,LABEL+'需要'+q+'和'+q); missing=match(s,LABEL+'需要'+q+'和未知时间')
            require(m or missing,'unconsumed_joint_clause')
            n=qualified_label((m or missing)[1]);demands.append((n,c,bool(missing)))
    require(set(fixed)=={'opening','capacity','cash_commit','time_commit'} and query and 2<=len(demands)<=4,'joint_slots_or_plan_count')
    require(len({n for n,_,_ in demands})==len(demands),'duplicate_plan_identity')
    opening=one(fixed['opening']); require(opening.unit in ('CNY','yuan_local'),'cash_unit')
    dt=date.fromisoformat(as_of); start=(dt-timedelta(days=dt.weekday())).isoformat();end=(dt+timedelta(days=6-dt.weekday())).isoformat()
    cash=Pool('self','cash:week:'+start,opening.unit,'cash')
    time=Pool('self','time:week:'+start,'min','time')
    facts=[]
    def fact(id,role,pool,c,a,plan=None):
        receipts.append(proof(c,a,id,role))
        if role not in ('demand','pending'): anchors.append(c)
        return Fact(id,role,pool,0,a.low if a else 0,a.low if a else None,c.anchor,plan=plan)
    facts += [fact('opening','opening',cash,fixed['opening'],opening),
              fact('capacity','capacity',time,fixed['capacity'],one(fixed['capacity'],'min')),
              fact('cash_commit','committed',cash,fixed['cash_commit'],one(fixed['cash_commit'],cash.unit)),
              fact('time_commit','committed',time,fixed['time_commit'],one(fixed['time_commit'],'min'))]
    for n,c,missing in demands:
        if missing:
            ca=one(c,cash.unit);ta=None
        else:
            require(len(c.amounts)==2 and {a.unit for a in c.amounts}=={cash.unit,'min'},'dual_unit_pair')
            ca=next(a for a in c.amounts if a.unit==cash.unit);ta=next(a for a in c.amounts if a.unit=='min')
        facts.extend([fact('demand:'+n+':cash','demand',cash,c,ca,n),fact('demand:'+n+':time','demand',time,c,ta,n)])
    if pending: facts.append(fact('pending_refund','pending',cash,pending,one(pending,cash.unit)))
    state=Snapshot(tuple(facts),1);names={n for n,_,_ in demands}
    for turn in clauses[1:]:
        require(len(turn)==1,'revision_cardinality');c=turn[0]
        m=match(c.shape,LABEL+'(价格|时间)改成'+q)
        require(m,'revision_scope');n=qualified_label(m[1]);require(n in names,'revision_identity')
        suffix='cash' if m[2]=='价格' else 'time';target='demand:'+n+':'+suffix
        old=next(f for f in state.facts if f.id==target); a=one(c,old.pool.unit)
        new=replace(old,low=a.low,high=a.low,version=old.version+1,anchor=c.anchor)
        after=state.change(state.fingerprint,target,new);receipts.append(proof(c,a,target,'revision'))
        old_new.append({'id':target,'old':state.fingerprint,'new':after.fingerprint,'version':new.version});state=after
    # Every hard obligation must map exactly to its original source and recognized role.
    # CG11's ambiguous price-cap blocker may not be silently accepted.
    allc=[c for turn in clauses for c in turn]
    blockers=view['semantic'].get('blocking_obligations',[])
    require(len({b.get('id') for b in blockers})==len(blockers),'duplicate_native_blocker')
    for b in blockers:
        if not b.get('hard'): continue
        sp=b.get('span',{}); candidates=[c for c in allc if c.anchor.literal==b.get('source') and [c.anchor.start,c.anchor.end]==[sp.get('start'),sp.get('end')]]
        require(len(candidates)==1 and candidates[0] in anchors and b.get('condition') is None
                and candidates[0] is fixed['time_commit'] and b.get('field')=='constraint'
                and b.get('status')=='UNKNOWN' and b.get('reason')=='VERIFY_BOUND'
                and not b.get('matches') and b.get('operator') is None and not b.get('subject'),'unbound_native_joint_obligation')
    result=evaluate(state,names); alternatives=compare(state)
    rows={r['pool']['kind']:r for r in result['rows']}
    require(set(rows)=={'cash','time'},'joint_constraints_missing')
    slack=[rows[k]['slack'][0] if rows[k]['slack'][0]==rows[k]['slack'][1] else None for k in ('cash','time')]
    unknown=[f.plan for f in state.facts if f.role=='demand' and f.high is None]
    return {**empty(result['status']),'slack':slack,'maximal':alternatives['maximal_guaranteed_feasible'],
            'result':result,'alternatives':alternatives,'source_proof':receipts,'revision_chain':old_new,
            'state_fingerprint':state.fingerprint,'scope':{'start':start,'end':end,'schedule_guarantee':False},
            'question':('请问'+unknown[0]+'预计需要多少时间？') if result['status']=='UNKNOWN' and len(unknown)==1 else None,
            'native_blockers_retained':blockers,'qualification':'AGGREGATE_READ_ONLY_ONLY'}

def clarify(clauses,view,as_of):
    """Only close exactly the immediately preceding PF2 price-vs-cap conflict.
    Recompute prior scope using source-backed current graph; retain native blocker.
    Separate research role confirmation from native claim confirmation.
    """
    require(len(clauses)>=3 and len(clauses[-1])==2,'clarification_cardinality')
    first,last=clauses[-1];m=match(first.shape,LABEL+'的实际价格是'+q)
    require(m and last.shape=='不是预算上限' and not last.amounts,'clarification_role')
    name=qualified_label(m[1]);a=one(first)
    kind,r,state,receipts,revisions,hard_sources,alts,_=typed_scope(clauses[:-1],view,as_of)
    require(kind=='resources' and state and revisions and len(clauses[-2])==1,'clarification_requires_cash_revision')
    previous=clauses[-2][0]
    require(previous.shape==name+'价格改成'+Q and one(previous).low==a.low and one(previous).unit==a.unit,'clarification_value_target_scope')
    require(revisions[-1]['id']=='demand:'+name,'clarification_lineage')
    conflicts=native_hard_conflicts(view['semantic'].get('blocking_obligations',[]),clauses,hard_sources,receipts)
    require(len(conflicts)==1 and conflicts[0]['proposal_id']=='demand:'+name and conflicts[0]['source']==previous.anchor.literal,'no_matching_native_conflict')
    claims=[c for c in view['claims'] if c.get('source')==previous.anchor.literal and c.get('kind')=='revision' and c.get('field')=='cost_max' and c.get('status')=='PROVISIONAL']
    require(len(claims)==1 and claims[0].get('source_revision')==view['revision']-1 and claims[0].get('value')==str(a.low),'native_conflict_revision_identity')
    require(len(r['rows'])==1,'cash_scope')
    return {**empty('ROLE_CLARIFIED_TRIAL'),'slack':[r['rows'][0]['slack'][0],None],
            'maximal':alts,'underlying_status':r['status'],'result':r,
            'source_proof':receipts+[proof(first,a,'demand:'+name,'user_role_clarification')],
            'negative_role_anchor':asdict(last.anchor),'revision_chain':revisions,'state_fingerprint':state.fingerprint,
            'native_blockers_retained':view['semantic']['blocking_obligations'],'native_conflict_claim_id':claims[0]['id'],
            'qualification':'USER_CLARIFIED_RESEARCH_ROLE_NATIVE_CLAIM_STILL_PROVISIONAL'}

def project(view,as_of):
    if view.get('temporary_analysis_withdrawn'): return empty('WITHDRAWN')
    try:
        eligibility(view);clauses=quantities(view)
        if any(c.shape==f'本周我有{Q}可支配现金' for c in clauses[0]):
            result=joint(clauses,view,as_of)
        elif any(c.shape==f'本月我有{Q}可支配现金' for c in clauses[0]):
            prev=prior_project(view,as_of)
            if prev['status']!='OUTSIDE_FRAGMENT':
                result={**empty(prev['status']),'slack':[prev['value'],None] if prev['value'] is not None else None,
                        'maximal':prev['alternatives'] if prev['status']!='NEEDS_ROLE_CONFIRMATION' else None,
                        'question':prev['question'],'prior_bridge':prev}
            else: result=clarify(clauses,view,as_of)
        else: raise Closed('outside_scope')
        result['dependency']=digest({'session':view['session_instance'],'revision':view['revision'],'as_of':as_of,'turns':[t['raw_turn']['raw_sha256'] for t in view['semantic']['turns']]})
        return result
    except (Closed,ValueError,TypeError,KeyError,IndexError) as e: return empty('OUTSIDE_FRAGMENT',str(e))

def current(receipt,view,as_of):
    return 'dependency' in receipt and digest(receipt)==digest(project(view,as_of))
