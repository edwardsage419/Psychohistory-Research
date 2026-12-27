"""PF18: immutable source constraints + exact joint residual scheduling.
Research-only local state; no real ledger, action, payment or calendar side effect.
"""
from segments import *
from intake import draft
REPLAN='确认仅调整所列剩余任务的研究排程，不改变实际、付款责任或原预测'
FLEX='REMAINING_TIME_FLEXIBLE_NO_UNREPORTED_USE_OR_FIXED_APPOINTMENT'
REPORT18='确认这份白话报告与补充事实，仅保存研究核销及剩余承诺'
CONFIRM18='CONFIRMED_COMPLETE_DECLARED_WINDOW_AND_EXACT_SOURCE_FIELDS'
MAX_TASKS=8
NODE_LIMIT=50000
def uid(b,t):return taskkey(b,t)
def ref_key(r):
    need(isinstance(r,list) and len(r)==2,'task_reference_pair');return uid(label(r[0]),label(r[1]))
def pair(k):return json.loads(k)
def active(s):
    return {uid(bid,x['task']):dict(bundle=bid,placement=x) for bid,b in port(s)['bundles'].items() if b['status']=='HELD' for x in b['placements']}
def check_snapshot(s,b,snap):
    ds=snap['descriptors'];need(snap['digest']==hashval(ds),'source_snapshot_integrity')
    need(len(ds)==len(b['selection'])==len(b['source_hashes']),'source_snapshot_count')
    for d,e,h in zip(ds,b['selection'],b['source_hashes'],strict=True):
        need({k:d[k] for k in e}==e,'source_mapping_changed')
        v=s['records'][e['record']]['versions'][e['revision']-1]
        need(d['forecast_hash']==h==v['forecast_hash']==hashval(v['forecast']),'frozen_forecast_integrity')
    return ds
def original_map(row):return {x['task']:x for x in row.get('original_placements',row['placements'])}
def task_constraints(s,bid,snap):
    b=port(s)['bundles'][bid];ds=check_snapshot(s,b,snap);rules={};edges=set()
    for d in ds:
        q=d['problem'];tm=d['tasks'];am=d['accounts'];need(set(tm)==set(q['tasks']) and len(set(tm.values()))==len(tm),'source_task_mapping')
        for n,t in q['tasks'].items():
            k=uid(bid,tm[n]);need(t['pay_at']=='START','unsupported_original_payment_timing')
            sig=dict(account=am[t['account']],minor=t['minor'],minutes=t['minutes'])
            z=rules.setdefault(k,dict(sig=sig,windows=[]));need(z['sig']==sig,'shared_source_definition_conflict')
            z['windows'].append(dict(release=t['release'],deadline=t['deadline'],available=q['available'],occupied=q['occupied']))
        for a,z in q['dependencies']:edges.add((uid(bid,tm[a]),uid(bid,tm[z])))
    orig=original_map(b);need(set(rules)=={uid(bid,t) for t in orig},'source_task_coverage')
    for k,r in rules.items():
        x=orig[pair(k)[1]];need(all(x[f]==v for f,v in r['sig'].items()),'original_witness_signature_mismatch')
    return rules,edges
def permitted(rule,c,x):
    begin,step,n=c['begin'],c['step'],c['n'];length=x['minutes']//step
    if length<=0 or x['minutes']%step:return []
    free=set(c['free'])
    for w in rule['windows']:free&=time_set(w['available'],begin,step,n)-blocked_set(w['occupied'],begin,step,n)
    return [i for i in range(n-length+1) if set(range(i,i+length))<=free and all(clock(w['release'])<=begin+timedelta(minutes=i*step) and begin+timedelta(minutes=(i+length)*step)<=clock(w['deadline']) for w in rule['windows'])]
def slot(c,x):
    q=(clock(x['start'])-c['begin']).total_seconds()/(c['step']*60);need(q.is_integer(),'placement_grid');return int(q)
def state_of(s,k):
    if k in active(s):return 'ACTIVE'
    v=registry(port(s))['items'].get(k)
    if v:return status_item(v)
    return 'UNKNOWN'
def work_exists(s,k):
    return any(v['task_key']==k for v in port(s).get('segment_log',{}).get('work',{}).values())
def edge_set(s,snaps):
    rules={};edges=set()
    for bid,snap in snaps.items():
        r,e=task_constraints(s,bid,snap);rules.update(r);edges|=e
    for z in port(s).get('replan_links',[]):edges.add(tuple(z))
    return rules,edges

def solve_domains(dom,length,previous,movable,edges,limit=NODE_LIMIT):
    """Bounded independent contiguous-grid DFS with exact proof/limit classification.
    Objective: keep previously scheduled movable tasks in place, then minimize shift.
    Unscheduled tasks have no artificial previous start. Fixed tasks have singleton domains.
    """
    need(type(limit)is int and 1<=limit<=NODE_LIMIT,'node_limit')
    names=sorted(dom);pred={k:set() for k in names}
    for a,b in edges:need(a in pred and b in pred and a!=b,'dependency_domain');pred[b].add(a)
    order=[];left=set(names)
    while left:
        ready=sorted((k for k in left if pred[k]<=set(order)),key=lambda k:(len(dom[k]),k))
        if not ready:return dict(status='INFEASIBLE',reason='dependency_cycle',placements=None,nodes=0,optimal=True)
        k=ready[0];order.append(k);left.remove(k)
    if any(not dom[k] for k in names):return dict(status='INFEASIBLE',reason='empty_task_window',placements=None,nodes=0,optimal=True)
    used=0;places={};nodes=0;limited=False;best=None;best_obj=None
    def penalty(k,i):
        old=previous.get(k)
        return (0,0) if old is None or k not in movable else (int(i!=old),abs(i-old))
    def visit(j,mask,cost):
        nonlocal nodes,limited,best,best_obj
        if best_obj is not None and cost>best_obj[:2]:return
        if j==len(order):
            obj=(*cost,tuple(places[k] for k in names))
            if best_obj is None or obj<best_obj:best_obj=obj;best=dict(places)
            return
        k=order[j];l=length[k]
        for i in sorted(dom[k],key=lambda i:(penalty(k,i),i)):
            if nodes>=limit:limited=True;return
            nodes+=1
            bm=((1<<l)-1)<<i
            if bm&mask or any(places[a]+length[a]>i for a in pred[k]):continue
            d=penalty(k,i);places[k]=i;visit(j+1,mask|bm,(cost[0]+d[0],cost[1]+d[1]));del places[k]
            if limited:return
    visit(0,used,(0,0))
    if best is None:return dict(status='UNKNOWN' if limited else 'INFEASIBLE',reason='search_limit' if limited else 'no_joint_schedule',placements=None,nodes=nodes,optimal=not limited)
    return dict(status='FEASIBLE',reason='bounded_witness' if limited else 'optimal_grid_witness',placements=best,nodes=nodes,optimal=not limited,objective=dict(moved=best_obj[0],shift_slots=best_obj[1]))

def replan_transition(state,req,now,snaps,*,limit=NODE_LIMIT):
    s=deepcopy(state);p=port(s);b=p['basis'];need(b and clock(b['as_of'])==now.replace(second=0,microsecond=0),'fresh_basis_required')
    exact(req,'id scope movable links source');label(req['id']);need(req['scope']==FLEX,'explicit_time_flexibility_required')
    need(req['id'] not in {v['id'] for v in p.get('replans',[])},'replan_identity_already_used')
    need(isinstance(req['movable'],list) and isinstance(req['links'],list) and len(req['links'])<=12,'replan_fields')
    acts=active(s);need(1<=len(acts)<=MAX_TASKS,'active_task_limit')
    move=[ref_key(x) for x in req['movable']];need(move and len(move)==len(set(move)) and set(move)<=set(acts),'explicit_movable_active_tasks')
    need(set(snaps)=={v['bundle'] for v in acts.values()},'all_active_bundle_sources_required')
    rules,edges=edge_set(s,snaps);need(set(acts)<=set(rules),'incomplete_active_source')
    added=[]
    for e in req['links']:
        need(isinstance(e,list) and len(e)==2,'dependency_pair');a,z=map(ref_key,e)
        need(a!=z and z in acts and state_of(s,a) in ('ACTIVE','COMPLETE'),'new_link_requires_known_predecessor_active_successor')
        added.append((a,z))
    need(len(added)==len(set(added)),'duplicate_links')
    edges|=set(added)
    need(len(edges)<=32,'dependency_limit')
    # Explicit actual usage/commitment scope. A stale scheduled task is not movable just because it is in the past.
    for k,v in acts.items():
        x=v['placement'];need(x['minutes']>0 and x['minutes']%15==0,'cash_only_or_off_grid_remainder_needs_separate_reconciliation')
        if x.get('schedule_status')=='UNSCHEDULED':need(k in move,'unscheduled_task_not_selected')
        else:need(clock(x['start'])>=now,'elapsed_task_requires_actual_reconciliation')
    active_edges=[]
    for a,z in sorted(edges):
        if z not in acts:continue
        if a in acts:
            need(not work_exists(s,z),'successor_already_worked_with_unfinished_predecessor')
            active_edges.append((a,z))
        else:need(state_of(s,a)=='COMPLETE','predecessor_not_reported_complete')
    c=basis_check(b)
    # Keep all cash reserves at current cutoff, independently of chosen dates.
    cap=cap_result(registry(p)) if registry(p)['epoch'] is not None else dict(cash_spent=0,time_spent=0,cash_remaining=b['cash_cap'],time_remaining=b['time_cap'])
    cash=cash_prefix(c,c['fixed']+[(0,x['placement']['account'],-x['placement']['minor'],'replan:'+k,'hold') for k,x in acts.items()])
    gaps=dict(cash=max(0,sum(x['placement']['minor'] for x in acts.values())-cap['cash_remaining']),time=max(0,sum(x['placement']['minutes'] for x in acts.values())-cap['time_remaining']))
    base=dict(caps=cap,gaps=gaps,account_margin=cash['minimum_margin'],pending_excluded=c['excluded'],active_tasks=len(acts),source_hashes={k:x['digest'] for k,x in snaps.items()})
    if any(gaps.values()) or not cash['pass_']:return None,norm(dict(status='INFEASIBLE',reason='remaining_resource_shortfall',**base))
    dom={};lens={};old={}
    for k,v in acts.items():
        x=v['placement'];need(x['account']==rules[k]['sig']['account'],'remaining_account_changed')
        allowed=permitted(rules[k],c,x);lens[k]=x['minutes']//15
        prior=None if x.get('schedule_status')=='UNSCHEDULED' else slot(c,x);old[k]=prior
        dom[k]=allowed if k in move else [prior] if prior in allowed else []
    solved=solve_domains(dom,lens,old,set(move),active_edges,limit)
    if solved['status']!='FEASIBLE':return None,norm(dict(**solved,**base))
    placed=[];changes=[]
    for k,v in sorted(acts.items()):
        row=p['bundles'][v['bundle']];x=v['placement'];i=solved['placements'][k];y={**x,'start':utcstamp(c['begin']+timedelta(minutes=i*15)),'end':utcstamp(c['begin']+timedelta(minutes=(i+lens[k])*15))}
        if x.get('schedule_status')=='UNSCHEDULED':y['schedule_status']='SCHEDULED'
        row.setdefault('original_placements',deepcopy(row['placements']))
        if k in move:
            row.setdefault('replan_witness',{})[x['task']]=deepcopy(y)
            row['placements']=[y if z['task']==x['task'] else z for z in row['placements']]
        placed.append(dict(bundle=v['bundle'],**y))
        if old[k]!=i:changes.append(dict(bundle=v['bundle'],task=x['task'],before=None if old[k] is None else [x['start'],x['end']],after=[y['start'],y['end']]))
    for bid,snap in snaps.items():p['bundles'][bid].setdefault('source_snapshot',deepcopy(snap))
    p['replan_links']=[list(e) for e in sorted(set(tuple(z) for z in p.get('replan_links',[]))|set(added))]
    # Validate complete witness against the prior account/cap validator, preserving every amount and minute.
    check=remaining_status(b,held(s),cap);need(check['status']=='CONSISTENT','joint_witness_postcheck')
    p.setdefault('replans',[]).append(dict(id=req['id'],request_hash=hashval(req),basis_hash=hashval(b),changes=deepcopy(changes),links=deepcopy(p['replan_links']),objective=solved['objective'],optimal=solved['optimal']))
    return norm(s),norm(dict(**{k:v for k,v in solved.items() if k!='placements'},**base,placements=placed,changes=changes,links=[list(map(pair,e)) for e in active_edges],qualification='仅调整未来研究预约，所有原预测、付款与实际工作记录保留'))

def invalidate_after_advance(s,now):
    """Keep actual observations; suspend remaining dates that lost proof."""
    p=port(s);snaps={bid:row['source_snapshot'] for bid,row in p['bundles'].items() if row['status']=='HELD' and 'source_snapshot'in row}
    rules,edges=edge_set(s,snaps);c=basis_check(p['basis'])
    acts=active(s);invalid={}
    for k,v in acts.items():
        x=v['placement']
        if x.get('schedule_status')=='UNSCHEDULED':continue
        if k in rules and slot(c,x) not in permitted(rules[k],c,x):invalid[k]='source_window_changed'
    changed=True
    while changed:
        changed=False
        for a,z in edges:
            if z not in acts or z in invalid:continue
            x=acts[z]['placement']
            if x.get('schedule_status')=='UNSCHEDULED':continue
            if a in acts:
                y=acts[a]['placement']
                bad=a in invalid or y.get('schedule_status')=='UNSCHEDULED' or clock(y['end'])>clock(x['start']) or work_exists(s,z)
            else:bad=state_of(s,a)!='COMPLETE'
            if bad:invalid[z]='predecessor_not_proven_before_remaining_work';changed=True
    for k,reason in invalid.items():
        bid,tid=pair(k);x=acts[k]['placement'];x['schedule_status']='UNSCHEDULED'
    if invalid:p.setdefault('invalidated_schedules',[]).append(dict(as_of=utcstamp(now),reasons=invalid,basis_hash=hashval(p['basis'])))
    return invalid

def recovery18(s,now):
    p=port(s);r=remaining17(s);reg=registry(p)
    if not p.get('replan_links'):return recovery17(s,now)
    if clock(p['basis']['as_of'])!=now.replace(second=0,microsecond=0):return dict(status='UNKNOWN',reason='stale_basis',options=[])
    if r['unscheduled']:return dict(status='REPLAN_REQUIRED',options=[])
    if r['status']=='CONSISTENT':return dict(status='NO_CONFLICT',options=[])
    fixed={v['bundle'] for v in reg['items'].values() if status_item(v)=='PARTIAL'}
    names=sorted(b for b,x in p['bundles'].items() if x['status']=='HELD' and b not in fixed)
    if len(names)>6 or any(clock(x['start'])<now for x in held(s)):return dict(status='UNKNOWN',options=[],reason='recovery_scope')
    acts=active(s);opts=[]
    for n in range(1,len(names)+1):
        for drop in combinations(names,n):
            if any(set(o['defer'])<set(drop) for o in opts):continue
            # A proposed removal must not leave a dependent successor with an uncompleted predecessor.
            if any(a in acts and z in acts and pair(a)[0] in drop and pair(z)[0] not in drop for a,z in p['replan_links']):continue
            rest=[x for bid,b in p['bundles'].items() if bid not in drop and b['status']=='HELD' for x in b['placements']]
            if remaining_status(p['basis'],rest,r['caps'])['status']=='CONSISTENT':
                opts.append(dict(defer=list(drop),qualification='仅条件试算，需另行确认整组未使用且无索取，以及相关依赖'))
    return dict(status='OPTIONS_ONLY' if opts else 'NO_RECOVERY_BY_DEFERRAL',options=opts,protected_partial_bundles=sorted(fixed))

def advance18(s,req,now):
    """Reuse PF17 exactly; temporarily supply confirmed replan envelope, then restore frozen originals."""
    working=deepcopy(s);originals={}
    for bid,b in port(working)['bundles'].items():
        if b.get('replan_witness'):
            true=deepcopy(b['original_placements']);originals[bid]=true
            for q in b['original_placements']:
                w=b['replan_witness'].get(q['task'])
                if w:q.update(start=utcstamp(min(clock(q['start']),clock(w['start']))),end=utcstamp(max(clock(q['end']),clock(w['end']))))
    fresh,result=advance(working,req,now);p=port(fresh)
    for bid,true in originals.items():
        p['bundles'][bid]['original_placements']=true
        for x in true:
            v=registry(p)['items'].get(uid(bid,x['task']))
            if v:v['forecast_placement']=deepcopy(x)
    invalid=invalidate_after_advance(fresh,now)
    # An observed event may contradict the plan. Preserve the declaration, flag missing precedence evidence.
    # A completion report in the same window is insufficient proof of completion before the successor began.
    prior_work=port(s).get('segment_log',{}).get('work',{})
    new_work=p.get('segment_log',{}).get('work',{})
    snaps={bid:row['source_snapshot'] for bid,row in p['bundles'].items() if 'source_snapshot' in row and row['status'] in ('HELD','RECONCILED')}
    _,edges=edge_set(fresh,snaps)
    alerts=[]
    for wid,v in sorted(new_work.items()):
        if wid in prior_work or v.get('legacy'):continue
        for a,z in sorted(edges):
            if z==v['task_key'] and state_of(s,a)!='COMPLETE':
                alerts.append(dict(work_segment=wid,predecessor=pair(a),successor=pair(z),status='PREDECESSOR_COMPLETION_UNPROVEN_AT_WORK_START'))
    if alerts:p.setdefault('actual_dependency_alerts',[]).extend(alerts)
    status=remaining17(fresh)
    return norm(fresh),norm(dict(result,**status,recovery=recovery18(fresh,now),invalidated_schedules=invalid,actual_dependency_alerts=alerts))

class ReplanHistory(SegmentHistory):
    def replay_historical(self,s,owner,entry):
        # Recover exact historical original descriptor for legacy bundles only. Never infer from an old placement.
        v=s['records'][entry['record']]['versions'][entry['revision']-1];f=v['forecast'];need(hashval(f)==v['forecast_hash'],'forecast_integrity')
        b=f['binding'];need(self.owns_session(owner,b) is True,'source_owner_not_verified')
        view=self.options._live(b);asof=stamp(f['as_of']);frame=norm(candidate(view,asof,asof.date()))
        snap=norm(dict(binding=b,version='pf13/1',frame=frame,card=card(frame)))
        need(hashval(snap)==f['trial_digest'] and frame['source_sha256']==f['source_sha256'],'historical_trial_replay_mismatch')
        x=next((x for x in frame['rows'] if x['id']==f['selected']),None)
        need(x and x['base']=='FEASIBLE' and x['base_result']['status']=='FEASIBLE','source_not_feasible')
        need({k:x[k] for k in ('minor','minutes','benefit')}==f['prediction'] and set(x['problem']['tasks'])==set(f['tasks']),'frozen_source_mismatch')
        return norm(dict(**entry,problem=x['problem'],forecast_hash=v['forecast_hash']))
    def snapshots(self,s,owner):
        p=port(s);result={}
        for bid,b in p['bundles'].items():
            if b['status']!='HELD':continue
            d=b.get('source_snapshot')
            if d is None:
                ds=[self.replay_historical(s,owner,e) for e in b['selection']];d=dict(descriptors=ds,digest=hashval(ds),method='EXACT_HISTORICAL_REPLAY')
            check_snapshot(s,b,d);result[bid]=d
        return result
    def portfolio_accept(self,owner,token,nonce,digest,action):
        # Store source windows/dependencies in the same transaction as original PF15 reservation.
        try:
            with self.lock,self.hub._lock,self.j.tx(True) as db:
                b=self.take('portfolio15',nonce,digest,owner,action);s,g,h=self.j.read(db,owner,token)
                need(self.portfolio_body(s,g,owner,b['bundle'],b['selection'],b['replace'])==b and b['result']['status']=='FEASIBLE','source_or_basis_or_journal_changed')
                ds=[self.source_descriptor(s,owner,e) for e in b['selection']]
                need([d['forecast_hash'] for d in ds]==b['source_hashes'],'source_hashes_changed')
                p=port(s)
                for e in b['selection']:p['bindings'][e['record']]=dict(tasks=e['tasks'],accounts=e['accounts'],events=e['events'])
                for bid in b['replace']:
                    p['bundles'][bid]['status']='REPLACED';p['bundles'][bid]['replaced_by']=b['bundle']
                p['bundles'][b['bundle']]=dict(status='HELD',selection=b['selection'],placements=b['result']['placements'],basis_hash=b['basis_hash'],source_hashes=b['source_hashes'],review_digest=hashval(b),source_snapshot=dict(descriptors=ds,digest=hashval(ds),method='RESERVATION_ATOMIC_CAPTURE'))
                n=self.j.write(db,owner,s,g,h,dict(kind='sandbox_reserve18',bundle=b['bundle'],replaced=b['replace'],review_hash=hashval(b),source_digest=hashval(ds)))
            self.items.pop(nonce,None);return safe('RESEARCH_RESERVED_ONLY',local_reservation_write=True,record_write=True,generation=n)
        except (ValueError,TypeError,KeyError,AttributeError,IndexError,OverflowError,sqlite3.Error) as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def cancel_body(self,s,g,owner,bundle):
        # Cross-record links are not silently deleted by legacy cancel/replace.
        links=port(s).get('replan_links',[]);need(not any(bundle in (pair(a)[0],pair(z)[0]) and state_of(s,z)=='ACTIVE' for a,z in links),'linked_bundle_requires_dependency_reconciliation')
        return super().cancel_body(s,g,owner,bundle)
    def advance_body(self,s,g,owner,req):
        f,r=advance18(s,req,self.hub._clock())
        return norm(dict(owner=owner,generation=g,request=req,action=ADVANCE,state_hash=hashval(f),result=r)),f
    def replan_body(self,s,g,owner,req):
        f,r=replan_transition(s,req,self.hub._clock(),self.snapshots(s,owner))
        return norm(dict(owner=owner,generation=g,request=req,action=REPLAN,state_hash=hashval(f) if f else None,result=r)),f
    def replan_review(self,owner,token,req):
        try:
            with self.lock,self.hub._lock,self.j.tx() as db:
                s,g,h=self.j.read(db,owner,token);b,f=self.replan_body(s,g,owner,req)
                if f is None:return safe(b['result']['status'],preview=b['result'],record_write=False)
                return self.issue('replan18',b,dict(action=REPLAN,**b['result']))
        except (ValueError,TypeError,KeyError,AttributeError,IndexError,OverflowError,sqlite3.Error) as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def replan_accept(self,owner,token,nonce,digest,action):
        try:
            with self.lock,self.hub._lock,self.j.tx(True) as db:
                b=self.take('replan18',nonce,digest,owner,action);s,g,h=self.j.read(db,owner,token)
                fresh,f=self.replan_body(s,g,owner,b['request']);need(f is not None and fresh==b,'replan_or_journal_changed')
                n=self.j.write(db,owner,f,g,h,dict(kind='synthetic_replan18',review_hash=hashval(b),state_hash=b['state_hash']))
            self.items.pop(nonce,None);return safe('RESEARCH_REPLANNED_ONLY',record_write=True,local_reservation_write=True,generation=n,solution=b['result'])
        except (ValueError,TypeError,KeyError,AttributeError,IndexError,OverflowError,sqlite3.Error) as e:return safe('UNKNOWN',reason=str(e),record_write=False)

def compile_report(s,g,text,confirm,now):
    """One explicit confirmation compiles bounded PF17 source candidates into exact request.
    No general parser, no implicit source identity, no authorization before review.
    """
    d=draft(s,text);need(d['status']=='DRAFT_ONLY' and d['target'],'source_requires_clarification')
    exact(confirm,'id generation basis_hash source_hash scope accounts payment work refund remaining','full_report_confirmation_required')
    need(confirm['scope']==CONFIRM18,'explicit_complete_window_required')
    p=port(s);b=p['basis'];need(b is not None,'basis_required')
    need(type(confirm['generation'])is int and confirm['generation']==g and confirm['basis_hash']==hashval(b) and confirm['source_hash']==hashval(text),'stale_or_changed_source_confirmation')
    label(confirm['id']);fields={f['role']:f for f in d['fields']}
    bid,tid=d['target']['bundle'],d['target']['task'];row,item,cur,orig,k=resolve(s,dict(bundle=bid,task=tid))
    active_task=task_active(item,cur)
    def ev(f):return 'text:'+hashval(text)[:24]+':'+str(f['span'][0])+':'+str(f['span'][1])
    cash=[];labor=[];updates=[];f=fields.get('payment')
    if f:
        need(active_task and f['mode']=='delta','exact_new_payment_scope_required')
        if f['value']>0:
            q=confirm['payment'];exact(q,'receipt at');cash.append(dict(kind='PAY',bundle=bid,task=tid,receipt=q['receipt'],account=orig['account'],minor=f['value'],at=q['at'],scope=PAID,evidence=ev(f)))
        else:need(confirm['payment'] is None,'zero_payment_no_receipt')
    else:need(confirm['payment'] is None,'unanchored_payment_details')
    f=fields.get('work')
    if f:
        need(active_task and f['mode']=='delta','exact_new_work_scope_required')
        if f['value']>0:
            q=confirm['work'];exact(q,'segment start end');need((clock(q['end'])-clock(q['start'])).total_seconds()==f['value']*60,'source_work_duration_mismatch')
            labor.append(dict(bundle=bid,task=tid,segment=q['segment'],start=q['start'],end=q['end'],scope=WORK,evidence=ev(f)))
        else:need(confirm['work'] is None,'zero_work_no_interval')
    else:need(confirm['work'] is None,'unanchored_work_details')
    f=fields.get('refund')
    if f and f['mode']=='received_claim':
        need(f['value']>0,'positive_received_refund_required');q=confirm['refund'];exact(q,'receipt at ref_payment pending_id')
        cash.append(dict(kind='REFUND',bundle=bid,task=tid,receipt=q['receipt'],account=orig['account'],minor=f['value'],at=q['at'],scope=REFUND,ref_payment=q['ref_payment'],pending_id=q['pending_id'],evidence=ev(f)))
    else:need(confirm['refund'] is None,'pending_or_unanchored_refund_cannot_credit')
    # Calendar elapsed is never promoted. It may be retained as source evidence only.
    status=fields.get('task_status')
    if status:
        need(active_task,'terminal_task_cannot_reactivate')
        st=status['value'];rem=None
        if st=='PARTIAL':
            a,z=fields.get('remaining_cash'),fields.get('remaining_work')
            need(a is not None and z is not None and a['mode']=='upper_bound' and z['mode']=='upper_bound','explicit_remaining_upper_bounds_required')
            q=confirm['remaining'];exact(q,'schedule start end');rem=dict(minor=a['value'],minutes=z['value'],**q)
        else:need(confirm['remaining'] is None and all(fields[k]['value']==0 for k in ('remaining_cash','remaining_work') if k in fields),'terminal_requires_no_remainder')
        updates.append(dict(bundle=bid,task=tid,status=st,scope=PART if st=='PARTIAL' else DONE if st=='COMPLETE' else STOP,remaining=rem,evidence=ev(status)))
    else:
        need(not cash or all(x['kind']=='REFUND' for x in cash),'actual_needs_task_status')
        need(not labor and confirm['remaining'] is None and 'remaining_cash' not in fields and 'remaining_work' not in fields,'remaining_status_required')
    need(bool(cash or labor or updates),'no_reconciliable_event_in_source')
    req=dict(id=confirm['id'],prior=len(p['basis_history']),as_of=utcstamp(now.replace(second=0,microsecond=0)),scope=WINDOW,accounts=confirm['accounts'],cash=cash,work=labor,updates=updates)
    return norm(req),norm(dict(source_hash=hashval(text),basis_hash=hashval(b),generation=g,target=d['target'],fields=d['fields'],pending_refund_excluded=bool(fields.get('refund',{}).get('mode')=='pending'),calendar_elapsed_excluded='calendar_elapsed'in fields))

class UnifiedHistory(ReplanHistory):
    def progress(self,owner,token):
        try:
            with self.lock,self.j.tx(True) as db:
                s,g,h=self.j.read(db,owner,token);result=super().progress(owner,token)
                if result['status']=='PROGRESS_ONLY' and registry(port(s))['epoch'] is not None:
                    result['progress']['recovery']=recovery18(s,self.hub._clock())
                    result['progress']['actual_dependency_alerts']=deepcopy(port(s).get('actual_dependency_alerts',[]))
                return result
        except (ValueError,TypeError,KeyError,AttributeError,IndexError,OverflowError,sqlite3.Error) as e:return safe('UNKNOWN',reason=str(e),record_write=False)

    def report_body(self,s,g,owner,text,confirm):
        req,evidence=compile_report(s,g,text,confirm,self.hub._clock());f,r=advance18(s,req,self.hub._clock())
        # Store source hash + spans + roles, not raw report in local journal.
        clean={**evidence,'target':{k:v for k,v in evidence['target'].items() if k!='text'},'fields':[{k:v for k,v in x.items() if k!='text'} for x in evidence['fields']]}
        port(f).setdefault('report_bindings',[]).append(dict(request_id=req['id'],evidence=clean))
        return norm(dict(owner=owner,generation=g,text=text,confirmation=confirm,request=req,evidence=evidence,action=REPORT18,state_hash=hashval(f),result=r)),f
    def report_review(self,owner,token,text,confirm):
        try:
            with self.lock,self.j.tx() as db:
                s,g,h=self.j.read(db,owner,token);b,f=self.report_body(s,g,owner,text,confirm)
                return self.issue('report18',b,dict(action=REPORT18,evidence=b['evidence'],request=b['request'],**b['result']))
        except (ValueError,TypeError,KeyError,AttributeError,IndexError,OverflowError,sqlite3.Error) as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def report_accept(self,owner,token,nonce,digest,action):
        try:
            with self.lock,self.j.tx(True) as db:
                b=self.take('report18',nonce,digest,owner,action);s,g,h=self.j.read(db,owner,token)
                fresh,f=self.report_body(s,g,owner,b['text'],b['confirmation']);need(fresh==b,'report_source_or_journal_changed')
                n=self.j.write(db,owner,f,g,h,dict(kind='synthetic_report18',review_hash=hashval(b),source_hash=b['evidence']['source_hash'],state_hash=b['state_hash']))
            self.items.pop(nonce,None);return safe('REPORTED_SEGMENTS_RECONCILED_ONLY',record_write=True,local_reservation_write=True,generation=n,remaining=b['result'])
        except (ValueError,TypeError,KeyError,AttributeError,IndexError,OverflowError,sqlite3.Error) as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def text_replan_review(self,owner,token,text,request_id):
        # Restricted explicit command: exact names separated by Chinese list delimiter.
        # No inference of flexible appointments; the final confirmation is the authorization.
        try:
            need(isinstance(text,str) and text.startswith('重新安排') and len(text)<=240,'explicit_replan_command_required')
            names=[x.strip() for x in text[len('重新安排'):].split('、')];need(all(names) and len(names)<=MAX_TASKS,'explicit_task_names_required')
            with self.lock,self.hub._lock,self.j.tx() as db:
                s,g,h=self.j.read(db,owner,token);acts=active(s);p=port(s);moves=[]
                for name in names:
                    hits={uid(bid,t) for bid,b in p['bundles'].items() if b['status']=='HELD' for e in b['selection'] for alias,t in e['tasks'].items() if alias==name or t==name}
                    hits&=set(acts)
                    if len(hits)!=1:return safe('NEEDS_CLARIFICATION',question='请确认你想重新安排的具体任务。',record_write=False)
                    moves.append(pair(next(iter(hits))))
                req=dict(id=label(request_id),scope=FLEX,movable=moves,links=[],source=dict(hash=hashval(text),text=text))
                b,f=self.replan_body(s,g,owner,req)
                if f is None:return safe(b['result']['status'],preview=b['result'],record_write=False)
                return self.issue('replan18',b,dict(action=REPLAN,source_text=text,**b['result']))
        except (ValueError,TypeError,KeyError,AttributeError,IndexError,OverflowError,sqlite3.Error) as e:return safe('UNKNOWN',reason=str(e),record_write=False)
