"""Research-only cross-week aggregate trial from actual native CG11 semantic view.
Explicit complete cash commitments and time capacities by week, one cash pool.
No projected receipt used as cash. Same named plan includes its explicit segments.
No date-level schedule certification or native fact authority.
"""
import re
from dataclasses import asdict,replace
from datetime import date,timedelta
from bridge import Q,LABEL,Closed,require,quantities,one
from joint_bridge import qualified_label,proof,eligibility
from pf_contract import Pool,Fact,Snapshot,evaluate,compare,digest

QX=re.escape(Q)
W=('本周','下周')
def match(s,p):return re.fullmatch(p,s)
def empty(status,reason=None):return {'status':status,'cash_slack':None,'time_slack':None,'maximal':None,'reason':reason,'authority':'NONE','ledger_write':False,'native_fact_release':False,'execution':False}
def project(view,as_of):
    if view.get('temporary_analysis_withdrawn'):return empty('WITHDRAWN')
    try:
        eligibility(view);turns=quantities(view);first=turns[0];fixed={};plans=[];pending=None;query=False
        def slot(key,c):
            require(key not in fixed,'duplicate_resource_slot');fixed[key]=c
        for c in first:
            s=c.shape
            if s==f'本周我有{Q}可支配现金':slot(('opening',0),c)
            elif s==f'还有{Q}退款下周可能到账':
                require(pending is None,'multiple_pending');pending=c
            elif s=='能否同时完成':
                require(not query,'duplicate_query');query=True
            elif m:=match(s,'(本周|下周)只有'+QX):slot(('capacity',W.index(m[1])),c)
            elif m:=match(s,'(本周|下周)已经确定有'+QX+'必要支出'):slot(('cash_commit',W.index(m[1])),c)
            elif m:=match(s,'(本周|下周)必须保留'+QX+'处理已有任务'):slot(('time_commit',W.index(m[1])),c)
            elif m:=match(s,LABEL+'(本周|下周)需要'+QX+'和'+QX):
                name=qualified_label(m[1]);plans.append((name,W.index(m[2]),c))
            else:raise Closed('unconsumed_cross_week_clause')
        expected={('opening',0)}|{(k,b) for k in ('capacity','cash_commit','time_commit') for b in range(2)}
        require(set(fixed)==expected and query,'incomplete_week_commitments_or_capacity')
        names={name for name,_,_ in plans}
        require(2<=len(names)<=4 and len(plans)<=8 and len({(n,b) for n,b,_ in plans})==len(plans),'ambiguous_plan_segments')
        current=date.fromisoformat(as_of);require(current.weekday()==0,'midweek_remaining_capacity_requires_explicit_scope');first_day=current-timedelta(days=current.weekday())
        bounds=[{'start':(first_day+timedelta(days=7*i)).isoformat(),'end':(first_day+timedelta(days=7*i+6)).isoformat()} for i in range(2)]
        opening=one(fixed[('opening',0)]);require(opening.unit in ('CNY','yuan_local'),'cash_unit')
        cp=Pool('self','cash:current_and_next_week:'+bounds[0]['start'],opening.unit,'cash')
        tp=Pool('self','time:current_and_next_week:'+bounds[0]['start'],'min','time')
        facts=[];receipts=[];mandatory={}
        def add(id,role,pool,b,c,a,plan=None):
            pr={**proof(c,a,id,role),'bucket':b,'period':bounds[b]}
            receipts.append(pr);facts.append(Fact(id,role,pool,b,a.low,a.low,c.anchor,plan=plan))
            if id.startswith('time_commit:'):mandatory[(c.turn,c.anchor.start,c.anchor.end,c.anchor.literal)]=pr
        add('opening','opening',cp,0,fixed[('opening',0)],opening)
        for b in range(2):
            for key,role,pool in [('capacity','capacity',tp),('cash_commit','committed',cp),('time_commit','committed',tp)]:
                c=fixed[(key,b)];add(f'{key}:{b}',role,pool,b,c,one(c,pool.unit))
        for n,b,c in plans:
            require(len(c.amounts)==2 and {a.unit for a in c.amounts}=={cp.unit,'min'},'incompatible_plan_units')
            for kind,pool in [('cash',cp),('time',tp)]:
                a=next(a for a in c.amounts if a.unit==pool.unit)
                add(f'demand:{n}:{b}:{kind}','demand',pool,b,c,a,n)
        if pending:add('pending_refund','pending',cp,1,pending,one(pending,cp.unit))
        state=Snapshot(tuple(facts),2);revisions=[]
        for turn in turns[1:]:
            require(len(turn)==1,'revision_scope');c=turn[0]
            m=match(c.shape,LABEL+'(本周|下周)(价格|时间)改成'+QX);require(m,'unconsumed_revision')
            n,b,kind=qualified_label(m[1]),W.index(m[2]),'cash' if m[3]=='价格' else 'time'
            target=f'demand:{n}:{b}:{kind}';old=next((f for f in state.facts if f.id==target),None)
            require(old is not None,'revision_target_segment_not_found');a=one(c,old.pool.unit)
            new=replace(old,low=a.low,high=a.low,version=old.version+1,anchor=c.anchor)
            after=state.change(state.fingerprint,target,new);receipts.append({**proof(c,a,target,'revision'),'bucket':b,'period':bounds[b]})
            revisions.append({'id':target,'prior':state.fingerprint,'next':after.fingerprint,'version':new.version});state=after
        # A native blocker is only represented by the candidate if its exact occurrence is known.
        # It is never cleared from the host by this function.
        sem=view['semantic'];blockers=sem.get('blocking_obligations',[]);allc=[c for turn in turns for c in turn];bindings=[]
        for blocker in blockers:
            if not blocker.get('hard'):continue
            span=blocker.get('span',{});matches=[c for c in allc if c.anchor.literal==blocker.get('source') and [c.anchor.start,c.anchor.end]==[span.get('start'),span.get('end')]]
            require(len(matches)==1,'unbound_or_ambiguous_hard_obligation');c=matches[0]
            pr=mandatory.get((c.turn,c.anchor.start,c.anchor.end,c.anchor.literal))
            require(pr and blocker.get('field')=='constraint' and blocker.get('status')=='UNKNOWN' and blocker.get('reason')=='VERIFY_PERIOD' and blocker.get('condition') is None and blocker.get('reference') is None and blocker.get('operator') is None and not blocker.get('matches') and not blocker.get('subject'),'unbound_hard_role')
            turn=sem['turns'][c.turn];raw=turn['raw_turn'];actual=[x for x in turn['obligations'] if x==blocker]
            require(len(actual)==1 and raw['raw_sha256']==pr['raw_sha256'],'native_obligation_source_identity')
            bindings.append({'blocker_id':blocker['id'],'raw_revision':raw['revision'],'raw_sha256':raw['raw_sha256'],'source':c.anchor.literal,'span':span,'field':'committed_time','period':pr['period'],'bucket':pr['bucket'],'minutes':pr['number'],'source_node':pr['source_node']})
        require(len({(x['raw_revision'],x['blocker_id']) for x in bindings})==len(bindings),'duplicate_native_blocker')
        r=evaluate(state,names);a=compare(state);rows={(row['pool']['kind'],row['bucket']):row for row in r['rows']}
        require(set(rows)=={(u,b) for u in ('cash','time') for b in range(2)},'constraint_rows_incomplete')
        slack=lambda k:[rows[(k,b)]['slack'][0] for b in range(2)]
        dependency=digest({'session_instance':view['session_instance'],'revision':view['revision'],'as_of':as_of,'raw_hashes':[t['raw_turn']['raw_sha256'] for t in sem['turns']],'state':state.fingerprint,'bindings':bindings})
        return {**empty(r['status']),'cash_slack':slack('cash'),'time_slack':slack('time'),'maximal':a['maximal_guaranteed_feasible'],'result':r,
                'comparison':a,'periods':bounds,'proof':receipts,'revisions':revisions,'snapshot':state.fingerprint,'dependency':dependency,'native_blockers_retained':blockers,
                'obligation_bindings':bindings,'qualification':'WEEKLY_AGGREGATE_READ_ONLY_NO_DAY_SCHEDULE','as_of':as_of,'schedule_guarantee':False,'assumptions':['opening cash is current spendable balance before listed future commitments','necessary expenditure has not already been reflected in opening cash','weekly time quantities are remaining capacity at week start; no hidden commitments','same plan label denotes one candidate with all specified segments']}
    except (Closed,ValueError,TypeError,KeyError,IndexError,StopIteration) as e:return empty('OUTSIDE_FRAGMENT',str(e))
def current(receipt,view,as_of):return 'dependency' in receipt and digest(receipt)==digest(project(view,as_of))
