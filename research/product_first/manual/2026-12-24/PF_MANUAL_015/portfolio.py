"""PF15: source-bound saved choice -> dated shared resource overlay.
Synthetic prospective local reservations only. No actual settlement/action/production write.
"""
from decision_history import *
from dated_accounts import compile_problem, cash_prefix, clock, stamp as utcstamp, digest as problem_digest
from option_trial import candidate,card
from itertools import combinations
from datetime import timedelta
BASIS='确认当前共同资源和共同上限，旧预测不改写'
RESERVE='确认所选任务尚未执行或另行承诺，仅在本地研究账本预留资源'
CANCEL='确认尚未使用，释放这组研究预留'
REPLACE_HOLDS='确认原预留尚未使用，将原计划与新计划共同重排并替换研究预留'
SCOPE='REPORTED_OPENING_EXCLUDES_SANDBOX_HOLDS'
NEW_SCOPE='CONFIRMED_UNSTARTED_UNCOMMITTED'
CAP_SCOPE='EXPLICIT_JOINT_CAP_ACTIVE_AND_NEW_TASKS_ONLY'
MAX_GROUP=4
MAX_NODES=20000
def core_basis(b):
    return deepcopy({k:v for k,v in b.items() if k not in ('id','scope','cash_cap','time_cap','cap_scope')})
def basis_check(b):
    need(isinstance(b,dict) and set(b)=={'id','scope','cash_cap','time_cap','cap_scope','as_of','through','step','currency','calendar','accounts','available','occupied','holds','due','receipts','transfers'},'full_basis_required')
    label(b['id']);need(b['scope']==SCOPE,'explicit_unreflected_opening_scope_required')
    need(b['step']==15,'bounded_15_minute_grid_required')
    need(b['cap_scope']==CAP_SCOPE,'explicit_joint_cap_scope_required');integer(b['cash_cap']);integer(b['time_cap'],0,10080)
    p=core_basis(b);a=next(iter(p['accounts']),'')
    p.update(tasks={'__validation_sentinel__':dict(account=a,minor=0,minutes=15,release=p['as_of'],deadline=p['through'],pay_at='START',scope='NEW_UNCOMMITTED_TASK')},dependencies=[])
    return compile_problem(p)
def empty():
    return dict(basis=None,basis_history=[],bundles={},bindings={})
def port(s):return s.get('portfolio',empty())
def held(s):
    return [x for b in port(s)['bundles'].values() if b['status']=='HELD' for x in b['placements']]
def active_records(s):
    return {r['record'] for b in port(s)['bundles'].values() if b['status']=='HELD' for r in b['selection']}
def time_set(intervals,begin,step,n):
    # Exact overlap with grid slots. A partial slot does not grant capacity.
    return {i for i in range(n) if any(clock(a)<=begin+timedelta(minutes=i*step) and begin+timedelta(minutes=(i+1)*step)<=clock(b) for a,b in intervals)}
def blocked_set(intervals,begin,step,n):
    # Any overlap with an occupied interval makes the entire slot unavailable.
    return {i for i in range(n) if any(clock(a)<begin+timedelta(minutes=(i+1)*step) and begin+timedelta(minutes=i*step)<clock(b) for a,b in intervals)}
def mandatory_events(p):
    return {x['id']:(kind,x) for kind in ('holds','due','transfers') for x in p[kind] if kind!='transfers' or x['kind']=='COMMITTED_UNSETTLED_TRANSFER'}
def canonical_event(kind,x,accounts):
    o=deepcopy(x);o.pop('id')
    for k in ('account','from','to'):
        if k in o:o[k]=accounts[o[k]]
    for k in ('at','dispatch','arrival'):
        if k in o and o[k] is not None:o[k]=utcstamp(clock(o[k]))
    return kind,o
def check_source_obligations(b,p,acct,eventmap):
    current=mandatory_events(b);old=mandatory_events(p)
    need(isinstance(eventmap,dict) and set(eventmap)==set(old) and len(set(eventmap.values()))==len(eventmap),'explicit_mandatory_event_mapping_required')
    same={a:a for a in b['accounts']}
    for k,(kind,x) in old.items():
        target=current.get(eventmap[k]);need(target and canonical_event(kind,x,acct)==canonical_event(*target,same),'source_mandatory_event_unreconciled')
    for a,v in p['accounts'].items():need(b['accounts'][acct[a]]['reserve']>=v['reserve'],'source_reserve_floor_unreconciled')
    c=basis_check(b);begin,step,n=c['begin'],c['step'],c['n']
    need(blocked_set(p['occupied'],begin,step,n)<=blocked_set(b['occupied'],begin,step,n),'source_occupied_time_unreconciled')
def source_group(b,descriptors):
    """Canonical selected task definitions + source-specific slot domains."""
    c=basis_check(b);begin,n,step=c['begin'],c['n'],c['step'];tasks={};deps=set()
    for d in descriptors:
        p=d['problem'];taskmap=d['tasks'];acct=d['accounts']
        need(set(taskmap)==set(p['tasks']) and len(set(taskmap.values()))==len(taskmap),'bijective_task_mapping_per_record')
        need(set(acct)==set(p['accounts']) and len(set(acct.values()))==len(acct),'injective_account_mapping_per_record')
        need(set(acct.values())<=set(b['accounts']),'unknown_canonical_account')
        check_source_obligations(b,p,acct,d.get('events',{}))
        sourcefree=time_set(p['available'],begin,step,n)-blocked_set(p['occupied'],begin,step,n)
        for local,t in p['tasks'].items():
            canonical=label(taskmap[local]);need(t['pay_at']=='START','other_payment_timing_not_supported')
            # Original time window stays binding; a different current basis is an intersection.
            need(t['minutes']%step==0 and t['minutes']>0,'grid_duration_required')
            sig={'account':acct[t['account']],'minor':t['minor'],'minutes':t['minutes']}
            length=t['minutes']//step
            dom={i for i in range(n-length+1) if clock(t['release'])<=begin+timedelta(minutes=i*step) and begin+timedelta(minutes=(i+length)*step)<=clock(t['deadline']) and set(range(i,i+length))<=sourcefree}
            if canonical in tasks:
                need(tasks[canonical]['sig']==sig,'shared_task_definition_conflict')
                tasks[canonical]['domain']&=dom
            else:tasks[canonical]=dict(sig=sig,domain=dom)
        for a,z in p['dependencies']:
            deps.add((taskmap[a],taskmap[z]))
    need(1<=len(tasks)<=6,'canonical_task_limit')
    return tasks,sorted(deps)
def problem_with_holds(b,existing,tasks,deps):
    p=core_basis(b)
    for x in existing:
        need(x['account'] in p['accounts'],'existing_account_unresolved')
        need(clock(p['as_of'])<=clock(x['start'])<clock(x['end'])<=clock(p['through']),'elapsed_or_outside_existing_commitment')
        p['holds'].append(dict(id='sandbox:'+x['task'],account=x['account'],minor=x['minor'],scope='UNREFLECTED_EXISTING_HOLD'))
        p['occupied'].append([x['start'],x['end']])
    p['tasks']={k:{**v['sig'],'release':p['as_of'],'deadline':p['through'],'pay_at':'START','scope':'NEW_UNCOMMITTED_TASK'} for k,v in tasks.items()}
    p['dependencies']=[list(x) for x in deps]
    return p
def solve_group(b,descriptors,existing,limit=MAX_NODES):
    """Bounded DFS using prior PF11 validation & cash prefix; source-specific holes kept."""
    try:
        need(type(limit)is int and 1<=limit<=MAX_NODES,'node_limit')
        tasks,deps=source_group(b,descriptors)
        need(not set(tasks)&{x['task'] for x in existing},'active_shared_task_requires_reconciliation')
        p=problem_with_holds(b,existing,tasks,deps);c=compile_problem(p)
        # Explicit global caps cover all active sandbox holds and new unique tasks.
        required_cash=sum(x['minor'] for x in existing)+sum(v['sig']['minor'] for v in tasks.values())
        required_time=sum(x['minutes'] for x in existing)+sum(v['sig']['minutes'] for v in tasks.values())
        caps=dict(cash_required=required_cash,time_required=required_time,cash_cap=b['cash_cap'],time_cap=b['time_cap'],cash_shortfall=max(0,required_cash-b['cash_cap']),time_shortfall=max(0,required_time-b['time_cap']))
        if caps['cash_shortfall'] or caps['time_shortfall']:return dict(status='INFEASIBLE',reason='joint_declared_cap',placements=[],nodes=0,caps=caps)
        # Existing appointments must still fit current basis: do not silently remove them.
        base=basis_check(b);basefree=base['free'];occupied=set()
        for x in existing:
            n0=int((clock(x['start'])-c['begin']).total_seconds()//(c['step']*60));n1=int((clock(x['end'])-c['begin']).total_seconds()//(c['step']*60))
            slots=set(range(n0,n1))
            if not slots<=basefree or slots&occupied:return dict(status='INFEASIBLE',reason='existing_calendar_conflict',placements=[],nodes=0)
            occupied.update(slots)
        fixed=c['fixed'];margin=cash_prefix(c,fixed)
        if not margin['pass_']:return dict(status='INFEASIBLE',reason='existing_cash_or_mandatory_conflict',placements=[],cash=margin,nodes=0)
        # Current and proposed receipts are excluded by PF11's fixed prefix.
        dom={k:sorted(i for i in v['domain'] if set(range(i,i+c['tasks'][k]['length']))<=c['free']) for k,v in tasks.items()}
        if any(not v for v in dom.values()):return dict(status='INFEASIBLE',reason='no_task_window',placements=[],nodes=0)
        used=set();placed={};events=[];nodes=0;limited=False;witness=None;lastcash=None
        def visit(j):
            nonlocal nodes,limited,witness,lastcash
            if j==len(c['order']):
                lastcash=cash_prefix(c,fixed+events)
                if lastcash['pass_']:witness=deepcopy(placed);return True
                return False
            k=c['order'][j];t=c['tasks'][k]
            for i in dom[k]:
                if nodes>=limit:limited=True;return False
                nodes+=1;e=i+t['length'];slots=set(range(i,e))
                if slots&used or any(placed[a][1]>i for a in t['pred']):continue
                placed[k]=(i,e);used.update(slots);events.append((i,t['account'],-t['minor'],k,'task_payment'))
                if visit(j+1):return True
                events.pop();used.difference_update(slots);del placed[k]
                if limited:return False
            return False
        visit(0)
        if witness:
            out=[]
            for k,(i,e) in sorted(witness.items()):
                sig=tasks[k]['sig'];out.append(dict(task=k,account=sig['account'],minor=sig['minor'],minutes=sig['minutes'],start=utcstamp(c['begin']+timedelta(minutes=i*c['step'])),end=utcstamp(c['begin']+timedelta(minutes=e*c['step']))))
            return dict(status='FEASIBLE',reason='witness',placements=out,nodes=nodes,cash=lastcash,excluded=c['excluded'],task_count=len(tasks),caps=caps,basis_hash=problem_digest(p))
        return dict(status='UNKNOWN' if limited else 'INFEASIBLE',reason='search_limit' if limited else 'no_joint_witness',placements=[],nodes=nodes,cash=lastcash)
    except (ValueError,TypeError,KeyError,IndexError,OverflowError) as e:return dict(status='UNKNOWN',reason=str(e),placements=[],nodes=0)
def shortlist(b,desc,existing):
    """All nonempty subsets (<=4 records); only certified maximal subsets."""
    rows=[]
    for size in range(1,len(desc)+1):
        for subset in combinations(desc,size):
            result=solve_group(b,subset,existing)
            rows.append(dict(records=sorted(x['record'] for x in subset),status=result['status'],reason=result['reason']))
    feasible=[x for x in rows if x['status']=='FEASIBLE'];maximal=[]
    for x in feasible:
        sx=set(x['records'])
        if not any(sx<set(y['records']) and y['status']!='INFEASIBLE' for y in rows):maximal.append(x['records'])
    return dict(rows=rows,certified_maximal=maximal,unresolved=[x['records'] for x in rows if x['status']=='UNKNOWN'])
class PortfolioHistory(History):
    """Use PF14's local journal transaction and explicit review binding. No live resource authority."""
    def select_body(self,s,g,owner,record,prior,binding,chosen,action):
        need(record not in active_records(s),'active_reservation_requires_explicit_reconciliation')
        return super().select_body(s,g,owner,record,prior,binding,chosen,action)
    def basis_body(self,s,g,owner,basis,prior):
        p=port(s);c=basis_check(basis)
        need(clock(basis['as_of'])==self.hub._clock().replace(second=0,microsecond=0),'current_minute_basis_required')
        need(type(prior)is int and prior==len(p['basis_history']),'stale_basis_version')
        need(basis['id'] not in [x['id'] for x in p['basis_history']],'duplicate_basis_identity')
        old=p['basis']
        if old:
            need(set(old['accounts'])==set(basis['accounts']) and old['calendar']==basis['calendar'],'resource_identity_change_requires_reconciliation')
            need(clock(basis['as_of'])>=clock(old['as_of']),'backdated_basis')
            same={a:a for a in basis['accounts']}
            check_source_obligations(basis,old,same,{k:k for k in mandatory_events(old)})
            for a in basis['accounts']:
                if basis['accounts'][a]!=old['accounts'][a] or clock(basis['as_of'])!=clock(old['as_of']):
                    need(basis['accounts'][a]['basis']!=old['accounts'][a]['basis'],'fresh_account_source_required')
                need(not any(basis['accounts'][a]['basis']==x['accounts'][a]['basis'] for x in p['basis_history'][:-1]),'historic_account_source_reuse')
        for x in held(s):
            need(clock(basis['as_of'])<clock(x['start']) and clock(x['end'])<=clock(basis['through']),'elapsed_or_outside_existing_commitment')
            need(x['account'] in basis['accounts'],'existing_account_unresolved')
        # Preserve all existing holds. Changed reported basis is accepted even if it reveals overcommitment.
        return norm(dict(owner=owner,generation=g,prior=prior,action=BASIS,basis=basis))
    def basis_review(self,owner,token,basis,prior):
        try:
            with self.lock,self.j.tx() as db:
                s,g,_=self.j.read(db,owner,token);b=self.basis_body(s,g,owner,basis,prior)
                return self.issue('basis15',b,dict(action=BASIS,basis=b['basis'],existing_reservations=held(s),qualification='共同上限只覆盖已预留和新增任务；额外必付事项仍独立扣减。旧试算条件保留，用户确认以本次共同上限重算。现有预留仍保留，不核实真实余额'))
        except (ValueError,TypeError,KeyError,IndexError,OverflowError,sqlite3.Error) as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def basis_accept(self,owner,token,nonce,digest,action):
        try:
            with self.lock,self.j.tx(True) as db:
                b=self.take('basis15',nonce,digest,owner,action);s,g,h=self.j.read(db,owner,token)
                need(self.basis_body(s,g,owner,b['basis'],b['prior'])==b,'basis_changed')
                p=s.setdefault('portfolio',empty());p['basis']=b['basis'];p['basis_history'].append(b['basis'])
                n=self.j.write(db,owner,s,g,h,dict(kind='research_basis',basis_hash=hashval(b['basis'])))
            self.items.pop(nonce,None);return safe('BASIS_RECORDED_ONLY',record_write=True,generation=n)
        except (ValueError,TypeError,KeyError,IndexError,OverflowError,sqlite3.Error) as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def source_descriptor(self,s,owner,entry):
        need(isinstance(entry,dict) and set(entry)=={'record','revision','tasks','accounts','events','scope'} and entry['scope']==NEW_SCOPE,'explicit_source_mapping_required')
        r=s['records'].get(entry['record']);need(r and type(entry['revision']) is int and len(r['versions'])==entry['revision'],'current_saved_revision_required')
        v=r['versions'][-1];f=v['forecast'];need(hashval(f)==v['forecast_hash'],'forecast_integrity')
        need(not v['observations'],'reported_outcome_requires_reconciliation')
        need(self.hub._clock()<stamp(f['first_start']),'prior_possible_use_requires_reconciliation')
        b=f['binding'];need(self.owns_session(owner,b) is True,'source_session_owner_not_verified')
        # Recompute at the original forecast anchor, not at a fabricated current time.
        # The live source has to remain exactly at that original revision.
        view=self.options._live(b);asof=stamp(f['as_of']);frame=norm(candidate(view,asof,asof.date()))
        snap=norm(dict(binding=b,version='pf13/1',frame=frame,card=card(frame)))
        need(hashval(snap)==f['trial_digest'] and frame['source_sha256']==f['source_sha256'],'historical_trial_replay_mismatch')
        x=next((x for x in frame['rows'] if x['id']==f['selected']),None)
        need(x and x['base']=='FEASIBLE' and x['base_result']['status']=='FEASIBLE','selected_source_not_feasible')
        need({k:x[k] for k in ('minor','minutes','benefit')}==f['prediction'],'forecast_prediction_mismatch')
        need(set(x['problem']['tasks'])==set(f['tasks']),'forecast_task_mismatch')
        p=port(s);old=p['bindings'].get(entry['record'])
        if old:need(old==dict(tasks=entry['tasks'],accounts=entry['accounts'],events=entry['events']),'canonical_mapping_change_requires_reconciliation')
        return norm(dict(**entry,problem=x['problem'],forecast_hash=v['forecast_hash']))
    def preflight(self,owner,token,selection):
        try:
            with self.lock,self.hub._lock,self.j.tx() as db:
                s,g,_=self.j.read(db,owner,token)
                need(isinstance(selection,list) and 1<=len(selection)<=MAX_GROUP,'bounded_selection_required')
                need(len({e['record'] for e in selection})==len(selection),'duplicate_record')
                canonical={};descriptors=[];selected={e['record'] for e in selection};active=active_records(s)
                if selected&active:return safe('RECONCILIATION_REQUIRED',held_records=sorted(selected&active),question='是否保留原来的预留，并将新增计划与它共同重排？',record_write=False)
                for e in selection:
                    d=self.source_descriptor(s,owner,e);descriptors.append(d);p=d['problem'];tm=d['tasks'];am=d['accounts']
                    need(set(tm)==set(p['tasks']) and len(set(tm.values()))==len(tm),'bijective_task_mapping_per_record')
                    need(set(am)==set(p['accounts']) and len(set(am.values()))==len(am),'injective_account_mapping_per_record')
                    for k,x in p['tasks'].items():
                        n=label(tm[k]);v=dict(account=am[x['account']],minor=x['minor'],minutes=x['minutes'])
                        need(n not in canonical or canonical[n]==v,'shared_task_definition_conflict');canonical[n]=v
                need(len(canonical)<=6,'canonical_task_limit')
                per={}
                for x in canonical.values():per[x['account']]=per.get(x['account'],0)+x['minor']
                b=port(s)['basis'];partial=dict(required_cash_by_account=per,required_minutes=sum(x['minutes'] for x in canonical.values()),task_count=len(canonical))
                if b and clock(b['as_of'])==self.hub._clock().replace(second=0,microsecond=0):
                    r=solve_group(b,descriptors,held(s));return safe(r['status'],preview=r,**partial,qualification='当前报告基准下的只读重算；不预留，不执行',record_write=False)
                return safe('NEEDS_CLARIFICATION',qualification='仅核对冻结预测中的新增任务总量，未确认当前可用资源或计划冲突',
                   **partial,question='请确认当前共同资金和可安排时间是否仍与上次基准相同。' if b else '这几项计划共用的资金上限和可安排时间是多少？',record_write=False)
        except (ValueError,TypeError,KeyError,IndexError,OverflowError,sqlite3.Error) as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def portfolio_body(self,s,g,owner,bundle,selection,replace=None):
        label(bundle);p=port(s);need(p['basis'] and clock(p['basis']['as_of'])==self.hub._clock().replace(second=0,microsecond=0),'fresh_basis_required')
        need(bundle not in p['bundles'],'bundle_identity_already_used')
        need(isinstance(selection,list) and 1<=len(selection)<=MAX_GROUP,'bounded_selection_required')
        names=[e['record'] for e in selection];need(len(set(names))==len(names),'duplicate_record')
        replace=[] if replace is None else replace
        need(isinstance(replace,list) and len(replace)<=MAX_GROUP and len(set(replace))==len(replace),'explicit_replacement_bundles_required')
        old_records=set();old_hashes={}
        for bid in replace:
            check=self.cancel_body(s,g,owner,bid)
            old_hashes[bid]=check['held_hash'];old_records.update(e['record'] for e in p['bundles'][bid]['selection'])
        need(old_records<=set(names),'replacement_must_retain_all_prior_selected_records')
        need(not set(names)&(active_records(s)-old_records),'record_already_held')
        retained=[x for bid,row in p['bundles'].items() if bid not in replace and row['status']=='HELD' for x in row['placements']]
        ds=[self.source_descriptor(s,owner,e) for e in selection]
        result=solve_group(p['basis'],ds,retained)
        # Only compare subsets for determined conflict, not unresolved/contradictory mappings.
        alternatives=shortlist(p['basis'],ds,retained) if result['status']=='INFEASIBLE' and len(ds)>1 and not replace else None
        return norm(dict(owner=owner,generation=g,bundle=bundle,selection=selection,basis_hash=hashval(p['basis']),source_hashes=[d['forecast_hash'] for d in ds],action=REPLACE_HOLDS if replace else RESERVE,replace=replace,old_hashes=old_hashes,result=result,alternatives=alternatives))
    def portfolio_review(self,owner,token,bundle,selection,replace=None):
        try:
            with self.lock,self.hub._lock,self.j.tx() as db:
                s,g,_=self.j.read(db,owner,token);b=self.portfolio_body(s,g,owner,bundle,selection,replace);r=b['result']
                if r['status']!='FEASIBLE':return safe(r['status'],preview=r,alternatives=b['alternatives'],record_write=False)
                return self.issue('portfolio15',b,dict(action=b['action'],selection=selection,replace=b['replace'],placements=r['placements'],caps=r['caps'],resource_basis=port(s)['basis'],existing=held(s),qualification='仅研究预留，未执行付款、未核实实际余额、未承诺真实任务；未到账不进入可用资金'))
        except (ValueError,TypeError,KeyError,IndexError,OverflowError,sqlite3.Error) as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def portfolio_accept(self,owner,token,nonce,digest,action):
        try:
            with self.lock,self.hub._lock,self.j.tx(True) as db:
                b=self.take('portfolio15',nonce,digest,owner,action);s,g,h=self.j.read(db,owner,token)
                need(self.portfolio_body(s,g,owner,b['bundle'],b['selection'],b['replace'])==b and b['result']['status']=='FEASIBLE','source_or_basis_or_journal_changed')
                p=port(s)
                for e in b['selection']:p['bindings'][e['record']]=dict(tasks=e['tasks'],accounts=e['accounts'],events=e['events'])
                for bid in b['replace']:
                    p['bundles'][bid]['status']='REPLACED';p['bundles'][bid]['replaced_by']=b['bundle']
                p['bundles'][b['bundle']]=dict(status='HELD',selection=b['selection'],placements=b['result']['placements'],basis_hash=b['basis_hash'],source_hashes=b['source_hashes'],review_digest=hashval(b))
                n=self.j.write(db,owner,s,g,h,dict(kind='sandbox_replace' if b['replace'] else 'sandbox_reserve',bundle=b['bundle'],replaced=b['replace'],review_hash=hashval(b)))
            self.items.pop(nonce,None);return safe('RESEARCH_RESERVED_ONLY',local_reservation_write=True,record_write=True,generation=n)
        except (ValueError,TypeError,KeyError,IndexError,OverflowError,sqlite3.Error) as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def cancel_body(self,s,g,owner,bundle):
        row=port(s)['bundles'].get(bundle);need(row and row['status']=='HELD','active_bundle_required')
        need(all(self.hub._clock()<clock(x['start']) for x in row['placements']),'elapsed_commitment_requires_reconciliation')
        for e in row['selection']:
            v=s['records'][e['record']]['versions'][e['revision']-1]
            need(not v['observations'],'reported_use_requires_reconciliation')
        return norm(dict(owner=owner,generation=g,bundle=bundle,action=CANCEL,held_hash=hashval(row),placements=row['placements']))
    def cancel_review(self,owner,token,bundle):
        try:
            with self.lock,self.j.tx() as db:
                s,g,_=self.j.read(db,owner,token);b=self.cancel_body(s,g,owner,bundle)
                return self.issue('cancel15',b,dict(action=CANCEL,placements=b['placements'],qualification='释放未使用的研究预留；旧预测保留'))
        except (ValueError,TypeError,KeyError,IndexError,OverflowError,sqlite3.Error) as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def cancel_accept(self,owner,token,nonce,digest,action):
        try:
            with self.lock,self.j.tx(True) as db:
                b=self.take('cancel15',nonce,digest,owner,action);s,g,h=self.j.read(db,owner,token);need(self.cancel_body(s,g,owner,b['bundle'])==b,'reservation_changed')
                port(s)['bundles'][b['bundle']]['status']='CANCELED'
                n=self.j.write(db,owner,s,g,h,dict(kind='sandbox_cancel',bundle=b['bundle'],held_hash=b['held_hash']))
            self.items.pop(nonce,None);return safe('RESEARCH_RELEASED_ONLY',local_reservation_write=True,record_write=True,generation=n)
        except (ValueError,TypeError,KeyError,IndexError,OverflowError,sqlite3.Error) as e:return safe('UNKNOWN',reason=str(e),record_write=False)
