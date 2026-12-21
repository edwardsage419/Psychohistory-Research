"""Bounded lexical role composition, read-only research proposals.
No training, no native edits, no authority. Unknown is the default.
Use native quantities, predicates and question lexicon. All source spans are code points.
"""
from dataclasses import dataclass
from hashlib import sha256
from collections import defaultdict
from copy import deepcopy
from itertools import product
import re
from psychohistory.semantic_compiler import BOUNDED, scalar, QUESTION, WINDOW
from psychohistory.plan_language import LEXICON
from psychohistory.decision_query import RawTurn, replay, _digest

class Unknown(ValueError): pass
def require(ok,msg):
    if not ok: raise Unknown(msg)

LEX={
    'OWNER':('我',), 'AVAILABLE':('只有','有','还能','挤出','可用','剩下','腾出','可以腾出','还可','只剩'),
    'POOL':('手头','手上','可支配现金',*LEXICON['预算'],*LEXICON['时间']),
    'TASK':('需要','要','需','消耗'), 'COST':(*LEXICON['费用'],'花了','支出'),
    'DURATION':(*LEXICON['耗时'],'用了','用掉','用'),
    'INTENT':('想','打算','再','计划'), 'ACTUAL':('实际','最后'),
    'EDIT':('更正','改成','改为','调整为'), 'PENDING':('还没到账','没到账','尚未到账','未到账'),
    'ADD':('另有','还有','此外'), 'DEP':('依赖','依靠'), 'ALL':('都',),
    'FIRST':('得先','要先','需要先','先'), 'CONJ':('和','及','以及','与'),
    'OUTCOME_UNKNOWN':('没记录效果','未记录效果','没有记录结果','没记录结果'),
    'BUT':('但',), 'REVIEW':('复盘一下','复盘'), 'HELP':('帮我',),
    'PERIOD':('上周','上个月','上月'),
    'BLOCK':('没有','无需','不必','不用','不是','否认','别','不','未','没','承担','借','透支',
             '如果','假设','除非','否则','或者','或','可能','预计','估计','据说','听说','约','大约',
             '尚欠','已到账','第三方','他的','她的','朋友','同事','别人','他人','他们','她们','他','她',
             '至少','至多','不足','超过','最多','每人','总共','共计','合计','已有承诺','已承诺',
             '取消','撤回','放弃','暂停','免费','其余','之一','分别','各自','任意','任何','仅限',
             '之前','之后','然后','随后','后才','先后','截止','截至','最晚','必须','不得','只要','未确认','确认','执行','保存','代付','报销',
             '退款','欠','预留','已付','已经','尚未','待定','另一个','它','这个','那个','该','的')
}
WORDS=defaultdict(set)
for kind,words in LEX.items():
    for word in words: WORDS[word].add(kind)
# Same longest text, different role retains lexical candidates. Compatible
# synonyms with different length are maximal-munch only, a declared limitation.
ORDER=sorted(WORDS,key=lambda x:(-len(x),x))
SEPS='，。；！？,;!?\n'
MAX_CHART=128
@dataclass(frozen=True)
class Token:
    kind:str
    text:str
    start:int
    end:int
    value:int|None=None
    dim:int|None=None
    def receipt(self,rev):
        return dict(revision=rev,span=[self.start,self.end],surface=self.text,role=self.kind,
                    **({'dimension':self.dim,'amount':self.value} if self.kind=='Q' else {}))

def edges(raw,i):
    m=BOUNDED.match(raw,i)
    if m:
        try: q=scalar(m,100)
        except ValueError as e: raise Unknown(str(e))
        require(q['amount'] is not None and q['lower']==q['upper'] and not q['qualifier'],'nonexact_quantity')
        require(q['dimension']==1 or q['currency']=='CNY','unconfirmed_or_mixed_currency')
        return [Token('Q',m[0],i,m.end(),q['amount'],q['dimension'])]
    m=QUESTION.match(raw,i)
    if m:return [Token('QUERY',m[0],i,m.end())]
    m=WINDOW.match(raw,i)
    if m:return [Token('PERIOD',m[0],i,m.end())]
    for word in ORDER:
        if raw.startswith(word,i):
            return [Token(k,word,i,i+len(word)) for k in sorted(WORDS[word])]
    return []

def chart(raw):
    require(len(raw)<=1024,'length_limit')
    paths=[[]];i=0
    while i<len(raw):
        if raw[i] in ' \t\r': i+=1;continue
        if raw[i] in SEPS:
            tok=[Token('SEP',raw[i],i,i+1)]
        else:
            tok=edges(raw,i)
            if not tok:
                j=i+1
                require(re.fullmatch('[\u4e00-\u9fffA-Za-z]',raw[i]),'unrecognized_character')
                while j<len(raw) and re.fullmatch('[\u4e00-\u9fffA-Za-z]',raw[j]) and not edges(raw,j):
                    j+=1
                s=raw[i:j]
                require(len(s)<=18,'opaque_label')
                tok=[Token('LABEL',s,i,j)]
        require(all(t.kind!='BLOCK' for t in tok),'unresolved_scope_or_constraint:'+tok[0].text)
        paths=[p+[x] for p,x in product(paths,tok)]
        require(len(paths)<=MAX_CHART,'lexical_limit')
        i=tok[0].end
    return paths

def clauses(path):
    out=[];c=[]
    for t in path:
        if t.kind=='SEP':
            if c:out.append(c);c=[]
        else:c.append(t)
    if c:out.append(c)
    return out

def sig(c):return tuple(t.kind for t in c)
def qmap(c):
    q=[t for t in c if t.kind=='Q']
    require(len(q)>0 and len(set(t.dim for t in q))==len(q),'duplicate_or_absent_quantity')
    return {t.dim:t for t in q}
def scope(text):
    return {'这周':'本周','上个月':'上月','这个月':'本月'}.get(text,text)

def parse(c):
    k=sig(c);q=[t for t in c if t.kind=='Q'];names=[t.text for t in c if t.kind=='LABEL']
    if k in [('QUERY',),('REVIEW',),('HELP','REVIEW')]: return ('query',)
    if k in [('OUTCOME_UNKNOWN',),('BUT','OUTCOME_UNKNOWN')]: return ('outcome_unknown',)
    if k==('ADD','Q','PENDING') or k==('Q','PENDING'):
        require(q[0].dim==0,'pending_cash_only');return ('pending',q[0])
    if k==('LABEL','DEP','LABEL'):return ('deps',[(names[0],names[1])])
    if 'ALL' in k and 'FIRST' in k:
        idx=k.index('ALL'); require(k[idx:]==('ALL','FIRST','LABEL') and idx>=3 and idx%2==1
          and all(x==('LABEL' if j%2==0 else 'CONJ') for j,x in enumerate(k[:idx])),'unclosed_distributive_dependency')
        return ('deps',[(n,names[-1]) for n in names[:-1]])
    if k in [('LABEL','COST','EDIT','Q'),('LABEL','DURATION','EDIT','Q'),
             ('EDIT','LABEL','COST','Q'),('EDIT','LABEL','DURATION','Q')]:
        require(q[0].dim==(0 if 'COST' in k else 1),'revision_role_dimension')
        return ('edit',names[0],q[0])
    # Actual observation role and a single adjacent subject continuation.
    if k in [('LABEL','ACTUAL','COST','Q'),('LABEL','ACTUAL','DURATION','Q'),
             ('ACTUAL','LABEL','Q'),('ACTUAL','LABEL','COST','Q'),('ACTUAL','LABEL','DURATION','Q'),
             ('ACTUAL','COST','Q'),('ACTUAL','DURATION','Q')]:
        require(('COST' not in k or q[0].dim==0) and ('DURATION' not in k or q[0].dim==1),'actual_role_dimension')
        return ('actual',names[0] if names else None,q[0])
    # Explicit retrospective plan: period and plan intent are mandatory.
    if k in [('OWNER','PERIOD','INTENT','LABEL','Q'),('PERIOD','OWNER','INTENT','LABEL','Q'),('PERIOD','INTENT','LABEL','Q')]:
        p=next(t.text for t in c if t.kind=='PERIOD');require(p in ('上周','上月','上个月') and next(t.text for t in c if t.kind=='INTENT')=='计划','retrospective_scope')
        return ('past_plan',scope(p),names[0],q[0])
    # Shared resource roles: optional owner/period, then an availability predicate
    # or explicit resource field, and one or two typed resource quantities.
    if not names and q:
        j=0;p=None
        while j<len(k) and k[j] in ('PERIOD','OWNER'):
            if k[j]=='PERIOD':require(p is None,'multiple_periods');p=scope(c[j].text)
            j+=1
        pre=[]
        while j<len(k) and k[j] in ('AVAILABLE','POOL'):
            pre.append(c[j]);j+=1
        if pre and k[j:] in [('Q',),('Q','CONJ','Q')]:
            values=qmap(c)
            for t in pre:
                if t.kind=='POOL' and t.text in LEXICON['预算']: require(set(values)=={0},'pool_role_dimension')
                if t.kind=='POOL' and t.text in LEXICON['时间']: require(set(values)=={1},'pool_role_dimension')
            return ('pool',p,values)
    if len(names)==1 and q:
        if k in [('LABEL','TASK','Q','CONJ','Q'),('LABEL','TASK','Q'),
                 ('INTENT','COST','Q','LABEL','Q'),('COST','Q','LABEL','Q')]:
            if 'COST' in k:require([t.dim for t in q]==[0,1],'cost_duration_order')
            return ('task',names[0],qmap(c))
    raise Unknown('unsupported_role_signature:'+','.join(k))

def native_sources(v):
    require(not v.get('temporary_analysis_withdrawn') and not v.get('analysis') and not v['claims'],'nontrial_native_state')
    sem=v['semantic'];require(not sem.get('blocking_obligations'),'native_hard_obligation')
    texts=[x['text'] for x in v['dialogue'] if x['role']=='user'];turns=sem['turns']
    require(1<=len(texts)==len(turns)<=8,'source_count')
    raw=[]
    for i,(t,tr) in enumerate(zip(texts,turns,strict=True)):
        r=tr['raw_turn']
        require(r['raw_sha256']==sha256(t.encode()).hexdigest() and r['session_instance']==v['session_instance']
          and r['turn_index']==i and r['authority_generation']==0,'source_mismatch')
        raw.append(RawTurn(t,r['session_instance'],r['revision'],i,r['authority_generation']))
    require(turns[-1]['raw_turn']['revision']==v['revision'],'revision_mismatch')
    z=sem.get('decision_query')
    if z:
        require(z.get('authority')=='NONE' and z.get('scope')=='HYPOTHETICAL','native_authority')
        require(_digest(replay(raw,revision=v['revision'],model_diagnostics=False))==_digest(z),'native_replay_mismatch')
    return [(t,tr['raw_turn']) for t,tr in zip(texts,turns,strict=True)]

def arithmetic(pool,tasks):
    require(set(pool)=={0,1} and tasks and all(set(x)=={0,1} for x in tasks.values()),'incomplete_joint_resources')
    return {d:{'capacity':pool[d][0],'demand':sum(t[d][0] for t in tasks.values()),
              'gap':max(0,sum(t[d][0] for t in tasks.values())-pool[d][0])} for d in (0,1)}

def apply(sources,allpaths):
    pool={};tasks={};deps=set();pending=[];obs={};past={};period=None;history=[];outcome_unknown=False;receipts=[]
    def qval(q,r):return (q.value,q.receipt(r))
    for turn,(text,r) in enumerate(sources):
        rev=r['revision'];previous_actual=None;was_actual=False;seen=set();seen_actual=set();query=False
        cs=clauses(allpaths[turn])
        for c in cs:
            receipts.extend(t.receipt(rev) for t in c)
            a=parse(c);kind=a[0];q=None
            require(not query,'content_after_query')
            if kind=='query':query=True
            elif kind=='pool':
                require(turn==0 and not past and not obs,'pool_scope')
                p,qs=a[1:]
                if p:require(period in (None,p),'mixed_period');period=p
                require(not set(pool)&set(qs),'duplicate_pool')
                pool.update({d:qval(q,rev) for d,q in qs.items()})
            elif kind=='task':
                require(turn==0 and not past and not obs,'task_scope')
                n,qs=a[1:];require(n not in tasks,'duplicate_task')
                tasks[n]={d:qval(q,rev) for d,q in qs.items()}
            elif kind=='pending':
                require(turn==0 and not past and not obs,'pending_scope')
                pending.append(qval(a[1],rev))
            elif kind=='deps':
                require(turn==0 and not past and not obs,'dependency_scope')
                for e in a[1]:
                    require(e not in deps and e[0]!=e[1],'duplicate_or_self_dependency');deps.add(e)
            elif kind=='edit':
                n,q=a[1:];d=q.dim;require(turn>0 and n in tasks and d in tasks[n] and (n,d) not in seen and not obs and not past and not seen_actual,'unknown_or_duplicate_revision')
                before=arithmetic(pool,tasks);old=tasks[n][d];tasks[n][d]=qval(q,rev);after=arithmetic(pool,tasks)
                history.append({'subject':n,'dimension':d,'before':old,'after':tasks[n][d],'before_resources':before,'after_resources':after,
                                'unchanged_dimensions':[x for x in (0,1) if before[x]==after[x]]});seen.add((n,d))
            elif kind=='past_plan':
                require(turn==0 and not tasks and not pool and not past,'retrospective_plan_scope')
                period=a[1];past[(a[2],a[3].dim)]=qval(a[3],rev)
            elif kind=='actual':
                n,q=a[1:];n=n or (previous_actual if was_actual else None)
                require(not seen and period in ('本周','本月','今天','上周','上月'),'observation_scope_or_same_turn_edit')
                require(not history,'revision_requires_explicit_feedback_reference')
                require(n is not None and (n,q.dim) not in obs and ((n,q.dim) in past or (turn>0 and n in tasks and q.dim in tasks[n])),'unbound_actual_subject_or_plan')
                obs[n,q.dim]=qval(q,rev);seen_actual.add((n,q.dim));previous_actual=n
            elif kind=='outcome_unknown':
                require(bool(obs),'unbound_outcome');outcome_unknown=True
            else:raise Unknown('unknown_role')
            was_actual=kind=='actual'
        require(period is not None,'unbound_period')
        if turn==0 and not past:require(query,'missing_joint_query')
        if turn>0:require(bool(seen or seen_actual),'unrecognized_followup')
    require(all(a in tasks and b in tasks for a,b in deps),'unknown_dependency_subject')
    remaining=set(tasks)
    while remaining:
        ready={n for n in remaining if not any(a==n and b in remaining for a,b in deps)}
        require(ready,'dependency_cycle');remaining-=ready
    common=dict(period=period,authority='NONE',ledger_write=False,execution=False,handoff_eligible=False,
                source_receipts=receipts,pending_excluded=sum(x[0] for x in pending),dependencies=sorted(deps),revision_history=history,
                role_confirmation_required=True,schedule_authorized=False)
    if obs:
        require(not history or not past,'inconsistent_feedback')
        result=[]
        for (n,d),v in obs.items():
            ref=past.get((n,d)) or tasks[n][d]
            result.append(dict(subject=n,dimension=d,planned=ref[0],observed=v[0],delta=v[0]-ref[0],
                               plan_receipt=ref[1],observation_receipt=v[1]))
        return dict(common,status='CANDIDATE_FEEDBACK',observations=result,outcome='UNKNOWN',
                    explicit_missing_outcome=outcome_unknown,prospectively_frozen=False)
    require(not past,'past_plan_without_observation')
    a=arithmetic(pool,tasks)
    return dict(common,status='CANDIDATE_INSUFFICIENT' if any(x['gap'] for x in a.values()) else 'CANDIDATE_FEASIBLE',
                resources={'cash':a[0],'time':a[1]})

def propose(v):
    try:
        sources=native_sources(v);lattices=[chart(t) for t,_ in sources]
        count=1
        for p in lattices:count*=len(p)
        require(count<=MAX_CHART,'joint_chart_limit')
        candidates=[];errors=[]
        for paths in product(*lattices):
            try:candidates.append(apply(sources,paths))
            except Unknown as e:errors.append(str(e))
        require(len(candidates)==1,('ambiguous_roles' if candidates else (errors[0] if errors else 'no_parse')))
        return candidates[0]
    except (Unknown,ValueError,KeyError,TypeError) as e:
        return dict(status='UNKNOWN',reason=str(e),authority='NONE',ledger_write=False,execution=False,handoff_eligible=False)
