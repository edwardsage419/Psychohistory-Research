"""PF2 closed-role bridge consuming actual server-owned CG11 conversation views.
Research only. No claim release, storage, execution or production modifications.
Uses PF_MANUAL_001 solver unchanged. Entire supported grammar must be consumed.
"""
from dataclasses import dataclass, replace, asdict
import re
from hashlib import sha256
from pf_contract import Anchor, Pool, Fact, Snapshot, FrozenPlan, Observation, evaluate, compare, feedback, digest

Q='⟦Q⟧'
DELIMITERS=set('，。！？；,;!?\n ')
# Closed structural role patterns. Entity names and numeric amounts are variables,
# but scope, clause sequence, roles and inquiry must all be recognized.
LABEL=r'([\u4e00-\u9fff]{1,16})'
OPERATORS=('如果','假如','或者','否则','假设','不是','不买','不做','不用','必须','未到账','没到账','取消','撤回','转述','预计','大概','他人','别人的','替别人','原来','下周','上周','下月','上月','价格改','改成','包括','除外','除了','总计','合计','和','或','的')

class Closed(ValueError): pass

def require(ok,why):
    if not ok: raise Closed(why)


def label(s):
    require(re.fullmatch(LABEL,s) and not any(w in s for w in OPERATORS) and s not in ('它','这个','那个','他们','她','他','我'),'entity_requires_confirmation')
    return s


@dataclass(frozen=True)
class Amount:
    low: int
    unit: str
    literal_unit: str
    start: int
    end: int
    anchor: Anchor
    candidate_unit: str

@dataclass(frozen=True)
class Clause:
    turn: int
    anchor: Anchor
    shape: str
    amounts: tuple[Amount,...]
    node_id: str


def quantities(view):
    """Every lexical quantity occurrence must join one exact proposal span.
    Deduplicate repeated semantic field roles only by complete identical source.
    Re-derive ASCII integer units from literal, never trust lexical CNY for 元.
    """
    sem=view['semantic']; graph=sem.get('proposals'); turns=sem['turns']; texts=[m['text'] for m in view['dialogue'] if m['role']=='user']
    require(graph and graph['qualification']=='unconfirmed' and graph['authority']=='NONE' and not graph['truncated'],'graph_absent_or_truncated')
    require(len(texts)==len(turns) and 1<=len(texts)<=8,'turn_count')
    require(len({n['id'] for n in graph['nodes']})==len(graph['nodes']),'duplicate_node_identity')
    result=[]
    for i,(t,turn) in enumerate(zip(texts,turns,strict=True)):
        raw=sha256(t.encode()).hexdigest(); rt=turn['raw_turn']; require(rt['raw_sha256']==raw and rt['turn_index']==i and rt['session_instance']==view['session_instance'],'raw_turn_identity')
        lexical={}
        for q in turn.get('candidates',[]):
            if q['kind']!='quantity':
                require(q['kind']=='date','unrecognized_lexical_candidate')
                continue
            p=q['span']; ua=q.get('unit_anchor'); require(ua and q.get('authority')=='NONE','quantity_unit_or_authority')
            u=ua['span']; a,b,c,d=p['start'],p['end'],u['start'],u['end']; require(0<=a<b==c<d<=len(t),'quantity_span')
            token=t[a:b]; unit=t[c:d]; require(token==q['source'] and token.isascii() and token.isdigit() and unit==ua['source'] and str(int(token))==q['value'],'numeric_literal')
            if unit=='元': value,dimension=int(token),'yuan_local'
            elif unit=='人民币': value,dimension=int(token),'CNY'
            elif unit=='小时': value,dimension=60*int(token),'min'
            elif unit=='分钟': value,dimension=int(token),'min'
            else: raise Closed('unsupported_unit')
            require(value<=10**9,'value_bound')
            # Numeric/unit boundaries are exact; role is established only by closed clause production.
            k=(a,b,c,d); require(k not in lexical,'duplicate_lexical_span')
            lexical[k]=(Amount(value,dimension,unit,a,d,Anchor.make(t,t[a:d],a),q['unit']),q)
        used=set(); covered=0; clauses=[]
        for n in sorted((n for n in graph['nodes'] if n['turn']==i),key=lambda n:n['span'][0]):
            a,b=n['span']; require(covered<=a<b<=len(t) and all(x in DELIMITERS for x in t[covered:a]),'unconsumed_between_clauses')
            require(t[a:b]==n['source'] and n['digest']==raw and not n.get('guards'),'guard_or_source_mismatch')
            fields={}
            for f in n['fields']:
                p=f['anchor']; ua=f.get('unit_anchor'); require(ua,'unit_anchor_missing')
                u=ua['span']; key=(p['start'],p['end'],u['start'],u['end'])
                require(key in lexical and a<=key[0]<key[3]<=b,'unjoined_proposal')
                amount,q=lexical[key]; require(f['value']==q['value'] and f['unit']==q['unit'] and f['source']==n['source'] and ua==q['unit_anchor'],'proposal_value_conflict')
                fields[key]=amount
            expected={key for key in lexical if a<=key[0]<key[3]<=b}; require(set(fields)==expected and not used.intersection(expected),'quantity_coverage')
            used.update(expected); cur=a; shape=''; ordered=[]
            for key,amount in sorted(fields.items()):
                require(cur<=amount.start,'overlapping_quantities');shape+=t[cur:amount.start]+Q;cur=amount.end;ordered.append(amount)
            shape+=t[cur:b];require('⟦' not in t[a:b] and '⟧' not in t[a:b],'reserved_marker')
            clauses.append(Clause(i,Anchor.make(t,t[a:b],a),shape,tuple(ordered),n['id']));covered=b
        require(all(x in DELIMITERS for x in t[covered:]) and used==set(lexical),'unconsumed_suffix_or_quantity')
        result.append(clauses)
    return result


def one(c,unit=None):
    require(len(c.amounts)==1,'one_quantity_required'); a=c.amounts[0]
    if unit: require(a.unit==unit,'incompatible_unit')
    return a


def new_fact(id,role,pool,c,a,plan=None):
    # Anchors retain complete clauses even for coordinated quantity occurrences;
    # numerical occurrence receipts are retained independently in output.
    return Fact(id,role,pool,0,a.low,a.low,c.anchor,plan=plan)


def matches(shape,pattern): return re.fullmatch(pattern,shape)


def canonical_slots(first):
    """Single-turn role unification, independent of ordering of explicit blocks.
    Preserve original anchors; unmarked time demand continuations must stay adjacent.
    No interpretation of cross-period or multi-pool language.
    """
    if any(c.shape==f'本月我有{Q}可支配现金' for c in first):
        predicates=[lambda c:c.shape==f'本月我有{Q}可支配现金',lambda c:c.shape==f'已经确定有{Q}必要支出',
                    lambda c:c.shape.startswith('想买'),lambda c:c.shape=='都能买吗',lambda c:c.shape==f'还有{Q}退款没到账']
        slots=[[c for c in first if f(c)] for f in predicates]
        require(all(len(x)==1 for x in slots[:4]) and len(slots[4])<=1 and sum(map(len,slots))==len(first),'cash_unresolved_or_duplicate_role')
        return [c for group in slots for c in group]
    if any(c.shape in (f'本周只有{Q}',f'这周只有{Q}') for c in first):
        cap=[i for i,c in enumerate(first) if c.shape in (f'本周只有{Q}',f'这周只有{Q}')]
        mandatory=[i for i,c in enumerate(first) if c.shape==f'必须保留{Q}处理已有任务']
        query=[i for i,c in enumerate(first) if c.shape=='能否同时完成']
        require(len(cap)==len(mandatory)==len(query)==1,'time_unresolved_or_duplicate_role')
        fixed=set(cap+mandatory+query);demands=[i for i in range(len(first)) if i not in fixed]
        require(1<=len(demands)<=4 and demands==list(range(demands[0],demands[-1]+1)),'time_demand_not_contiguous')
        return [first[cap[0]],first[mandatory[0]],*[first[i] for i in demands],first[query[0]]]
    return first


def native_hard_conflicts(blockers,clauses,hard_sources,proof):
    """Do not silently flatten a native hard obligation into another role.
    A price revision competing with native cost_max receives conditional math only.
    """
    all_clauses=[c for turn in clauses for c in turn]; conflicts=[]
    for b in blockers:
        if not b.get('hard'): continue
        span=b.get('span',{}); positions=[c for c in all_clauses if c.anchor.literal==b.get('source') and (c.anchor.start,c.anchor.end)==(span.get('start'),span.get('end'))]
        require(len(positions)==1 and b.get('condition') is None,'unbound_native_hard_obligation')
        c=positions[0]
        if c.anchor.literal in hard_sources: continue
        revised=[p for p in proof if p['role']=='revision' and p['source_node']==c.node_id and p['turn']==c.turn]
        matches_=b.get('matches',[])
        require(len(revised)==1 and revised[0]['id'].startswith('demand:') and b.get('field')=='cost_max' and b.get('reason')=='AWAITING_CONFIRMATION' and b.get('status')=='PROVISIONAL' and not b.get('subject') and len(matches_)==1 and matches_[0].get('kind')=='revision' and matches_[0].get('source')==c.anchor.literal and matches_[0].get('value')==str(revised[0]['number']),'unbound_native_hard_obligation')
        require(matches_[0].get('unit')=='yuan' and revised[0]['qualified_unit']=='yuan_local','role_conflict_unit_mismatch')
        conflicts.append({'source':c.anchor.literal,'native_blocker':b,'proposal_id':revised[0]['id'],'conflict':'PRICE_VS_COST_CAP'})
    require(len(conflicts)<=1,'multiple_native_role_conflicts')
    return conflicts


def typed_scope(clauses,view,as_of):
    sem=view['semantic']; first=canonical_slots(clauses[0]); shapes=[c.shape for c in first]; q=re.escape(Q)
    require(first,'empty_case'); proof=[]; hard_sources=set(); revisions=[]
    def receipt(c,a,id,role):
        proof.append({'id':id,'role':role,'turn':c.turn,'source_node':c.node_id,'clause_span':[c.anchor.start,c.anchor.end],
                      'quantity_span':[a.start,a.end],'literal_unit':a.literal_unit,'number':a.low,'qualified_unit':a.unit,
                      'native_candidate_unit':a.candidate_unit,'raw_sha256':a.anchor.text_hash})
    def f(id,role,pool,c,a,plan=None):
        receipt(c,a,id,role); return new_fact(id,role,pool,c,a,plan)
    def revised(s,target,c,a):
        old=next((x for x in s.facts if x.id==target),None);require(old is not None and old.pool.unit==a.unit,'revision_target_or_dimension')
        receipt(c,a,target,'revision'); new=replace(old,low=a.low,high=a.low,version=old.version+1,anchor=c.anchor)
        changed=s.change(s.fingerprint,target,new);revisions.append({'id':target,'old':s.fingerprint,'new':changed.fingerprint,'version':new.version})
        return changed
    if shapes[0]==f'本月我有{Q}可支配现金':
        require(len(first) in (4,5) and shapes[1]==f'已经确定有{Q}必要支出' and shapes[3]=='都能买吗','cash_clause_sequence')
        cap=one(first[0]);require(cap.unit in ('CNY','yuan_local'),'cash_unit');pool=Pool('self','cash:session:'+as_of+':month',cap.unit,'cash')
        facts=[f('opening','opening',pool,first[0],cap),f('mandatory','committed',pool,first[1],one(first[1],cap.unit))]
        hard_sources.update((first[0].anchor.literal,first[1].anchor.literal))
        c=first[2]; require(c.shape.startswith('想买'),'cash_demand_intent'); pieces=c.shape[2:].split('和'); require(1<=len(pieces)<=4 and len(pieces)==len(c.amounts),'demand_coordination')
        labels=[]
        for piece,a in zip(pieces,c.amounts,strict=True):
            m=matches(piece,q+'的'+LABEL);require(m and a.unit==cap.unit,'demand_shape_or_unit');name=label(m[1]);require(name not in labels,'ambiguous_duplicate_entity');labels.append(name)
            facts.append(f('demand:'+name,'demand',pool,c,a,name))
        if len(first)==5:
            c=first[4];require(c.shape==f'还有{Q}退款没到账','refund_status_or_extra_clause');facts.append(f('pending_refund','pending',pool,c,one(c,cap.unit)))
        s=Snapshot(tuple(facts),1)
        for turn in clauses[1:]:
            require(len(turn)==1,'cash_revision_clause_count');c=turn[0];m=matches(c.shape,LABEL+'价格改成'+q);require(m,'cash_revision_shape');name=label(m[1]);require(name in labels,'ambiguous_revision_target');s=revised(s,'demand:'+name,c,one(c,cap.unit))
        r=evaluate(s,labels);return 'resources',r,s,proof,revisions,hard_sources,compare(s)['maximal_guaranteed_feasible'],None
    if shapes[0] in (f'本周只有{Q}',f'这周只有{Q}'):
        require(4<=len(first)<=7 and shapes[1]==f'必须保留{Q}处理已有任务' and shapes[-1]=='能否同时完成','time_clause_sequence')
        pool=Pool('self','time:session:'+as_of+':week','min','time');cap=one(first[0],'min');commit=one(first[1],'min')
        facts=[f('capacity','capacity',pool,first[0],cap),f('mandatory','committed',pool,first[1],commit)]
        hard_sources.update((first[0].anchor.literal,first[1].anchor.literal));labels=[]
        for i,c in enumerate(first[2:-1]):
            m=matches(c.shape,('我想' if i==0 else '')+LABEL+q);require(m,'time_demand_shape');name=label(m[1]);require(name not in labels,'duplicate_task');labels.append(name);facts.append(f('demand:'+name,'demand',pool,c,one(c,'min'),name))
        s=Snapshot(tuple(facts),1)
        for turn in clauses[1:]:
            require(len(turn)==2 and turn[0].shape in (f'这周临时只能腾出{Q}',f'本周临时只能腾出{Q}') and turn[1].shape==f'原来{Q}的任务还是要做','time_revision_scope')
            a=one(turn[1],'min');require(a.low==commit.low,'commitment_reaffirmation_conflict');receipt(turn[1],a,'mandatory','reaffirmation_only');hard_sources.update(c.anchor.literal for c in turn);s=revised(s,'capacity',turn[0],one(turn[0],'min'))
        r=evaluate(s,labels);return 'planning',r,s,proof,revisions,hard_sources,compare(s)['maximal_guaranteed_feasible'],None
    m=matches(shapes[0],'我上周计划投入'+q+LABEL)
    if m:
        require(len(first)==3 and shapes[1]==f'实际记录了{Q}' and shapes[2]=='我没有记录题目完成量','feedback_scope_or_outcome');name=label(m[1]);pa,oa=one(first[0],'min'),one(first[1],'min')
        receipt(first[0],pa,name,'retrospective_plan');receipt(first[1],oa,name,'observed_duration')
        plan=FrozenPlan(name,'previous_week:'+as_of,pa.low,first[0].anchor);obs=Observation(name,'previous_week:'+as_of,oa.low,first[1].anchor)
        r=feedback(plan,obs);r['status']='DESCRIPTIVE_FEEDBACK';r['prediction_frozen']=False; question=None
        require(len(clauses)<=2,'feedback_multiple_auth_turns')
        if len(clauses)==2:
            t=clauses[1];require(len(t)==2 and t[1].shape=='任务完成量仍未知','feedback_followup_shape');
            if t[0].shape=='允许保存这周记录': r['status']='NEEDS_AUTH_SCOPE';question='你要授权保存上周这条回顾，还是这周另一条记录？'
            elif t[0].shape=='允许保存上周记录': r['status']='NEEDS_NATIVE_AUTHORIZATION';question='已明确上周记录，仍需通过本地保存授权接口确认。'
            else: raise Closed('feedback_authorization_scope')
        return 'feedback',r,None,proof,revisions,hard_sources,[],question
    raise Closed('initial_scope_outside_fragment')


def project(view,as_of):
    base={'authority':'NONE','ledger_write':False,'execution':False,'as_of':as_of,'question':None,'state_fingerprint':None,'proof':[],'revisions':[],'value':None}
    if view.get('temporary_analysis_withdrawn'): return {**base,'status':'WITHDRAWN','reason':'native_temporary_withdrawal'}
    try:
        sem=view['semantic']; require(sem.get('trial',{}).get('authority')=='NONE' and not sem.get('decision_query') and view.get('analysis') is None and not any(c.get('confirmed_at') or c.get('withdrawn_at') for c in view['claims']),'native_readonly_eligibility')
        clauses=quantities(view)
        kind,r,state,proof,revisions,hard_sources,alternatives,question=typed_scope(clauses,view,as_of)
        conflicts=native_hard_conflicts(sem.get('blocking_obligations',[]),clauses,hard_sources,proof)
        status=r['status']; value=r['difference_minutes'] if kind=='feedback' else r['rows'][0]['slack'][0]
        if kind!='feedback': require(len(r['rows'])==1 and r['rows'][0]['slack'][0]==r['rows'][0]['slack'][1],'single_exact_resource')
        conditional=None
        if conflicts:
            conditional={'status':status,'value':value,'assumption':'the named item price is revised, not an expenditure cap'}
            status='NEEDS_ROLE_CONFIRMATION';value=None;name=conflicts[0]['proposal_id'].split(':',1)[1];question=f'你是更正{name}的价格，还是修改它的预算上限？'
        source_hashes=[t['raw_turn']['raw_sha256'] for t in sem['turns']];dependency=digest({'session':view['session_instance'],'revision':view['revision'],'sources':source_hashes,'as_of':as_of,'qualified_fields':proof})
        return {**base,'kind':kind,'status':status,'value':value,'question':question,'proof':proof,'revisions':revisions,'result':r,
                'alternatives':alternatives if not conflicts else [],'conditional_result':conditional,'native_role_conflicts':conflicts,'state_fingerprint':state.fingerprint if state else None,'dependency':dependency,
                'native_blockers_retained':sem.get('blocking_obligations',[]),'qualification':'CONDITIONAL_ONLY_PENDING_ROLE_CONFIRMATION' if conflicts else 'READ_ONLY_CONDITIONAL_TRIAL','native_fact_release':False}
    except (Closed,ValueError,KeyError,TypeError,IndexError) as exc:
        return {**base,'status':'OUTSIDE_FRAGMENT','reason':str(exc),'qualification':'NO_COMPUTATION'}


def current(receipt, view, as_of):
    """Server compares against current trusted host view; receipt is not authorization."""
    now=project(view,as_of)
    return 'dependency' in receipt and receipt['dependency']==now.get('dependency') and digest(receipt)==digest(now)
