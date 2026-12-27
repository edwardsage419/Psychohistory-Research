from periods import *
from probe13 import host,start,turn,B,Q
from native_replay import binding
from tempfile import TemporaryDirectory
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def ts(day,h,m=0):return f'{day}T{h:02d}:{m:02d}:00+08:00'
def dec(h,m=0):return ts('2026-12-31',h,m)
def jan(h,m=0):return ts('2027-01-01',h,m)
def jan2(h,m=0):return ts('2027-01-02',h,m)
READ=['reading','read'];WRITE=['writing','write']
def st(x):return x['status']
def account(a,b,id):return {'wallet':dict(opening=a,reserve=0,basis='wallet:'+id,currency='CNY'),'spare':dict(opening=b,reserve=0,basis='spare:'+id,currency='CNY')}
HOLD=dict(id='hold:external',account='wallet',minor=10000,scope='UNREFLECTED_EXISTING_HOLD')
DUE=dict(id='due:bill',account='wallet',minor=20000,at=dec(23),scope='UNHELD_MANDATORY_DEBIT')
REF=dict(id='pending:refund',account='wallet',minor=5000,at=dec(11),kind='PENDING_EXTERNAL_RECEIPT')
SAL=dict(id='pending:salary',account='wallet',minor=20000,at=jan(10),kind='PENDING_EXTERNAL_RECEIPT')
TR=dict(id='transfer:move',minor=10000,dispatch=dec(22),arrival=dec(22,30),kind='COMMITTED_UNSETTLED_TRANSFER',**{'from':'wallet','to':'spare'})
def basis(id,asof,end,bal,cash,time,available,holds=(),due=(),receipts=(),transfers=(),occupied=()):
 return dict(id=id,scope=SCOPE,cash_cap=cash,time_cap=time,cap_scope=CAP_SCOPE,as_of=asof,through=end,step=15,currency='CNY',calendar='cal',accounts=bal,available=available,occupied=list(occupied),holds=list(holds),due=list(due),receipts=list(receipts),transfers=list(transfers))
def rem(minor,minutes,schedule='UNSCHEDULED',start=None,end=None):return dict(minor=minor,minutes=minutes,schedule=schedule,start=start,end=end)
def update(k,status,remaining=None):
 return dict(bundle=k[0],task=k[1],status=status,scope=PART if status=='PARTIAL' else DONE if status=='COMPLETE' else STOP,remaining=remaining,evidence='fiction')
def pay(k,amount,at,r):return dict(kind='PAY',bundle=k[0],task=k[1],receipt=r,account='wallet',minor=amount,at=at,scope=PAID,evidence='fiction')
def refund(k,amount,at,r,root,pending=None):return dict(kind='REFUND',bundle=k[0],task=k[1],receipt=r,account='wallet',minor=amount,at=at,ref_payment=root,pending_id=pending,scope=REFUND,evidence='fiction')
def labor(k,a,z,r):return dict(bundle=k[0],task=k[1],segment=r,start=a,end=z,scope=WORK,evidence='fiction')
def ext(kind,**kw):return dict(kind=kind,scope=EXT_SCOPE,evidence='fiction',**kw)
def carry(k,m,t,a,z,mode=EXTEND_SCOPE):return dict(task=k,scope=CARRY_SCOPE,account='wallet',minor=m,minutes=t,window=None if a is None else dict(release=a,deadline=z,scope=mode,evidence='user-revisable-fiction'))
def request(id,prior,asof,ac,cash=(),work=(),updates=(),external=None):
 r=dict(id=id,prior=prior,as_of=asof,scope=WINDOW,accounts=ac,cash=list(cash),work=list(work),updates=list(updates))
 if external is not None:r.update(scope=EXTERNAL_SCOPE,external=list(external))
 return r
def setup(d,*,first=True):
 t=[clock(dec(9))];h=host(d,t);path=Path(d)/'journal.sqlite';j=Journal(path);o='fixture';tok=j.grant(o,True);oth=j.grant('other',True);owners={}
 owns=lambda w,b:owners.get((b['session_id'],b['session_instance']))==w;mono=[0.];g=PeriodHistory(h,j,owns_session=owns,mono=lambda:mono[0])
 def state():return j.view(o,tok)
 def ss():return state()['state']
 def save(r,choice='甲',text=B+Q):
  v=start(h,text);b=binding(v);owners[b['session_id'],b['session_instance']]=o
  q=g.select_review(o,tok,r,0,b,choice,SAVE);assert st(q)=='REVIEW_REQUIRED',q
  a=g.select_accept(o,tok,q['challenge'],q['digest'],SAVE);assert st(a)=='SAVED_FORECAST_ONLY',a
  return v
 def ent(r,l='阅读',c='read'):return dict(record=r,revision=1,tasks={l:c},accounts={'A':'wallet'},events={},scope=NEW_SCOPE)
 def act(q,method,action,who=o,token=tok,digest=None,gg=None):
  if 'challenge' not in q:return q
  return getattr(gg or g,method)(who,token,q['challenge'],digest or q['digest'],action)
 def advance(r):
  q=g.advance_review(o,tok,r);a=act(q,'advance_accept',ADVANCE);return a
 def reserve(bid,es):
  q=g.portfolio_review(o,tok,bid,es);assert st(q)=='REVIEW_REQUIRED',q
  a=act(q,'portfolio_accept',RESERVE);assert st(a)=='RESEARCH_RESERVED_ONLY',a
 def rollover(r):return g.rollover_review(o,tok,r)
 def roll(q,**kw):return act(q,'rollover_accept',ROLLOVER,**kw)
 def replan(id,move=([*READ],[*WRITE]),links=()):
  return g.replan_review(o,tok,dict(id=id,scope=FLEX,movable=list(move),links=list(links),source=None))
 def confirm_report(text,id,ac,payment=None,work=None,refund=None,remaining=None):
  v=g.draft_report(o,tok,text);assert st(v)=='DRAFT_ONLY',v
  return dict(id=id,generation=v['journal_generation'],basis_hash=v['basis_hash'],source_hash=v['source_hash'],scope=CONFIRM18,accounts=ac,payment=payment,work=work,refund=refund,remaining=remaining)
 read=save('a');alias=save('alias')
 writing=B.replace('写作要500人民币和2小时','写作要500人民币和1小时').replace('今天10点到15点','今天13点到15点')+Q
 save('b','乙',writing)
 bs=basis('dec-budget',dec(9),jan(0),account(200000,10000,'start'),90000,300,[[dec(10),dec(15)]],[HOLD],[DUE],[REF,SAL],[TR])
 q=g.basis_review(o,tok,bs,0);assert st(act(q,'basis_accept',BASIS))=='BASIS_RECORDED_ONLY'
 reserve('reading',[ent('a'),ent('alias')]);reserve('writing',[ent('b','写作','write')])
 q=replan('dependency',links=[[READ,WRITE]]);assert st(act(q,'replan_accept',REPLAN))=='RESEARCH_REPLANNED_ONLY',q
 if first:
  t[0]=clock(dec(12,30))
  r=request('first',1,dec(12,30),account(165000,10000,'first'),[pay(READ,35000,dec(10),'bank:dec-read')],[labor(READ,dec(10),dec(12,30),'work:first')],[update(READ,'PARTIAL',rem(5000,60))])
  a=advance(r);assert st(a)=='SEGMENTS_RECONCILED_REPORTED_ONLY',a
 return locals()
def closing(x,cap=65000,time=150):
 old=port(x['ss']())['basis'];balance=account(165000,20000,'boundary1')
 cl=request('close-dec',len(port(x['ss']())['basis_history']),jan(0),balance,work=[labor(READ,dec(13),dec(13,15),'work:dec-last')],updates=[update(READ,'PARTIAL',rem(5000,45))])
 ex=[ext('DEPOSIT',receipt='bank:other-income',account='wallet',minor=30000,at=dec(18)),
     ext('PAY_DUE',ref=DUE['id'],receipt='bank:bill-paid',account='wallet',minor=20000,at=dec(23)),
     ext('TRANSFER_SETTLED',ref=TR['id'],debit_receipt='bank:transfer-out',credit_receipt='bank:transfer-in',minor=10000,dispatch=dec(22),arrival=dec(22,30),**{'from':'wallet','to':'spare'})]
 b=basis('jan-budget',jan(0),jan2(0),balance,cap,time,[[jan(9),jan(14)]],[HOLD],receipts=[{**REF,'at':None},SAL])
 return dict(scope=CLOSE_SCOPE,closing=cl,external=ex,next_basis=b,carry=[carry(READ,5000,45,jan(9),jan(12)),carry(WRITE,50000,60,jan(10),jan(14))])
def main():
 exp=json.loads((ROOT/'contract_cases.json').read_text())['cases'];rows=[]
 def ck(k,v,detail=None):rows.append(dict(id=k,expected=exp[k],actual=v,pass_=exp[k]==v,detail=detail))
 def mt(k,v,detail=None):ck(k,'MATCH' if v else 'BAD',detail)
 with TemporaryDirectory() as d:
  x=setup(d);g=x['g'];o=x['o'];tok=x['tok'];t=x['t'];ss=x['ss'];state=x['state'];roll=x['roll'];rr=x['rollover'];act=x['act']
  original=deepcopy({b:original_map(r) for b,r in port(ss())['bundles'].items()});frozen={k:deepcopy(v['versions'][0]['forecast']) for k,v in ss()['records'].items()}
  r=closing(x);ck('early_boundary',st(rr(r)))
  t[0]=clock(jan(0));before=state()
  txt='结转下个周期，下期预算不超过650元，下期工时不超过2.5小时'
  draft=g.rollover_draft(o,tok,txt)
  mt('boundary_text_draft',st(draft)=='DRAFT_ONLY' and draft['conditional_only']['proposed_caps']==dict(cash_cap=65000,time_cap=150) and state()==before and draft['last_confirmed']['as_of']==port(ss())['basis']['as_of'],draft)
  mt('boundary_text_spans',all(txt[f['span'][0]:f['span'][1]].startswith('下期') and txt[f['quantity_span'][0]:f['quantity_span'][1]] in ('650','2.5') for f in draft['fields']))
  ck('boundary_text_unknown_preserved',st(g.rollover_draft(o,tok,txt+'，明天应该会有奖金')))
  ck('boundary_text_conflicting_caps',st(g.rollover_draft(o,tok,txt+'，下期预算不超过700元')))
  r['source']={**{k:draft[k] for k in ('source_hash','generation','basis_hash')},'text':txt}
  bad=deepcopy(r);bad['source']['generation']-=1;ck('boundary_text_stale',st(rr(bad)))
  bad=deepcopy(r);bad['next_basis']['cash_cap']=70000;ck('boundary_text_cap_mismatch',st(rr(bad)))
  ck('ordinary_advance_at_boundary',st(g.advance_review(o,tok,r['closing'])))
  ck('basis_reset_forbidden',st(g.basis_review(o,tok,r['next_basis'],2)))
  bad=deepcopy(r);bad['scope']='unknown';ck('scope_required',st(rr(bad)))
  bad=deepcopy(r);bad['next_basis']['as_of']=jan(0,15);ck('no_period_gap',st(rr(bad)))
  bad=deepcopy(r);bad['closing']['prior']=1;ck('closing_version',st(rr(bad)))
  bad=deepcopy(r);bad['next_basis']['id']='dec-budget';ck('old_basis_id_reuse',st(rr(bad)))
  bad=deepcopy(r);bad['carry'].pop();ck('all_carry_required',st(rr(bad)))
  bad=deepcopy(r);bad['carry'][1]=bad['carry'][0];ck('duplicate_carry',st(rr(bad)))
  bad=deepcopy(r);bad['carry'][0]['minor']=0;ck('carry_payment_unchanged',st(rr(bad)))
  bad=deepcopy(r);bad['carry'][1]['minutes']=45;ck('carry_time_unchanged',st(rr(bad)))
  bad=deepcopy(r);bad['carry'][0]['window']['scope']='hard-deadline';ck('no_implicit_deadline_extension',st(rr(bad)))
  bad=deepcopy(r);bad['carry'][0]['window']['release']=jan(9,5);ck('window_grid',st(rr(bad)))
  bad=deepcopy(r);bad['next_basis']['holds']=[];ck('external_hold_retained',st(rr(bad)))
  bad=deepcopy(r);bad['next_basis']['receipts'].pop();ck('pending_receipt_retained',st(rr(bad)))
  bad=deepcopy(r);bad['next_basis']['receipts'][0]['minor']=6000;ck('pending_amount_unchanged',st(rr(bad)))
  bad=deepcopy(r);bad['external'].pop(1);ck('elapsed_due_not_deleted',st(rr(bad)))
  bad=deepcopy(r);bad['external'].pop();ck('transfer_in_transit_not_credit',st(rr(bad)))
  bad=deepcopy(r);bad['external'][-1]['arrival']=dec(21);ck('transfer_arrival_order',st(rr(bad)))
  bad=deepcopy(r);bad['external'][1]['minor']=19000;ck('external_amount_tied',st(rr(bad)))
  bad=deepcopy(r);bad['external'][0]['receipt']='bank:dec-read';ck('external_task_receipt_reuse',st(rr(bad)))
  bad=deepcopy(r);bad['external'].extend([ext('OTHER_DEBIT',receipt='bank:extra-debit',account='wallet',minor=200000,at=dec(14)),ext('DEPOSIT',receipt='bank:later-credit',account='wallet',minor=200000,at=dec(19))]);ck('negative_prefix_despite_same_end',st(rr(bad)))
  bad=deepcopy(r);bad['next_basis']['accounts']['wallet']['opening']+=5000;ck('no_fake_opening_credit',st(rr(bad)))
  bad=deepcopy(r);bad['closing']['accounts']['wallet']['opening']+=5000;bad['next_basis']['accounts']=bad['closing']['accounts'];ck('closing_balance_reconciles',st(rr(bad)))
  bad=deepcopy(r);bad['next_basis']['holds'].append({**HOLD,'id':DUE['id']});ck('settled_external_id_not_reintroduced',st(rr(bad)))
  mt('rejected_attempts_no_write',state()==before)
  q=rr(r);mt('valid_rollover_preview',st(q)=='REVIEW_REQUIRED' and state()==before,q.get('reason'))
  assert st(q)=='REVIEW_REQUIRED',q
  z=q['review'];mt('close_caps_actual',z['closed']['body']['caps']==dict(cash_spent=35000,time_spent=165,cash_remaining=55000,time_remaining=135),z['closed'])
  mt('new_caps_independent',z['new_period']['caps']==dict(cash_spent=0,time_spent=0,cash_remaining=65000,time_remaining=150),z['new_period'])
  mt('carry_no_fake_slots',z['new_period']['status']=='REPLAN_REQUIRED' and len(z['new_period']['held'])==2 and all(v['start'] is None for v in z['new_period']['held']),z['new_period'])
  mt('opening_reconciled',z['new_basis']['accounts']==r['closing']['accounts'] and z['new_basis']['holds']==[HOLD] and len(z['new_basis']['receipts'])==2)
  ck('roll_wrong_action',st(act(q,'rollover_accept','execute payment')))
  ck('roll_wrong_digest',st(roll(q,digest='0'*64)))
  ck('roll_wrong_owner',st(roll(q,who='other',token=x['oth'])))
  # Same-journal independent preview; only one may commit.
  gg=PeriodHistory(x['h'],Journal(x['path']),owns_session=x['owns'],mono=lambda:x['mono'][0])
  q2=gg.rollover_review(o,tok,r);assert st(q2)=='REVIEW_REQUIRED'
  with x['j'].tx(True) as db:db.execute("CREATE TRIGGER fail_roll BEFORE INSERT ON events BEGIN SELECT RAISE(ABORT,'fault'); END")
  mt('roll_atomic_fault',st(roll(q))=='UNKNOWN' and state()==before)
  with x['j'].tx(True) as db:db.execute('DROP TRIGGER fail_roll')
  a=roll(q);assert st(a)=='PERIOD_RECORDED_RESEARCH_ONLY',a
  mt('roll_commit',a['record_write'] and not a['execution'] and not a['resource_ledger_write'])
  ck('roll_replay',st(roll(q)));ck('roll_racing_stale_review',st(act(q2,'rollover_accept',ROLLOVER,gg=gg)))
  p=port(ss());closed=deepcopy(p['period_closures'][0])
  mt('boundary_source_binding',p['period_text_bindings'][0]['source_hash']==hashval(txt) and all('text' not in v for v in p['period_text_bindings'][0]['fields']) and p['period_text_bindings'][0]['closed_digest']==closed['digest'])
  mt('original_forecasts_immutable',all(v['versions'][0]['forecast']==frozen[k] for k,v in ss()['records'].items()) and all(original_map(row)==original[b] for b,row in p['bundles'].items()))
  mt('identity_and_link_retained',set(active(ss()))=={uid(*READ),uid(*WRITE)} and p['replan_links']==[[uid(*READ),uid(*WRITE)]] and len(p['period_windows'])==2)
  mt('cross_period_protected_cash',sum(v['minor'] for v in held(ss()))==55000)
  ck('new_plan_unknown_until_replan',st(g.portfolio_review(o,tok,'illegal',[x['ent']('a')])))
  q=x['replan']('jan-replan');mt('cross_period_replan_preview',st(q)=='REVIEW_REQUIRED' and [(v['task'],v['start'],v['end']) for v in q['review']['placements']]==[('read',utcstamp(clock(jan(9))),utcstamp(clock(jan(9,45)))),('write',utcstamp(clock(jan(10))),utcstamp(clock(jan(11))))],q)
  a=act(q,'replan_accept',REPLAN);ck('cross_period_replan_commit',st(a))
  mt('new_window_original_source_separate',port(ss())['bundles']['reading']['source_snapshot']['descriptors'][0]['problem']['tasks']['阅读']['deadline']!=utcstamp(clock(jan(12))))
  # New month completion through the controlled natural-language bridge.
  t[0]=clock(jan(9,45));text='阅读，本次已付50元，本次已工作45分钟，已完成'
  c=x['confirm_report'](text,'jan-read',account(160000,20000,'jan-read'),dict(receipt='bank:jan-read',at=jan(9,15)),dict(segment='work:jan-read',start=jan(9),end=jan(9,45)))
  q=g.report_review(o,tok,text,c);a=act(q,'report_accept',REPORT18)
  mt('cross_period_text_completion',st(a)=='REPORTED_SEGMENTS_RECONCILED_ONLY' and a['remaining']['caps']==dict(cash_spent=5000,time_spent=45,cash_remaining=60000,time_remaining=105) and a['remaining']['lifetime']==dict(cash=40000,minutes=210),a)
  # Both an old-payment refund and independent pending salary arrive next period.
  t[0]=clock(jan(10));p=port(ss());base_len=len(p['basis_history'])
  r2=request('jan-income',base_len,jan(10),account(185000,20000,'jan-income'),[refund(READ,5000,jan(9,50),'bank:dec-refund','bank:dec-read',REF['id'])],external=[ext('RECEIVE_PENDING',ref=SAL['id'],receipt='bank:salary',account='wallet',minor=20000,at=jan(9,55))])
  bad=deepcopy(r2);bad['external'][0]['receipt']='bank:dec-refund';ck('same_receipt_task_external_rejected',st(g.advance_review(o,tok,bad)))
  bad=deepcopy(r2);bad['external'][0]['ref']=REF['id'];ck('same_pending_cannot_settle_twice',st(g.advance_review(o,tok,bad)))
  bad=deepcopy(r2);bad['cash']=[dict(kind='CORRECT_PAYMENT',bundle='reading',task='read',receipt='bank:dec-read',prior=1,minor=30000,scope=CORRECT_PAY,evidence='fiction')];bad['external']=[];bad['accounts']=account(165000,20000,'bad-correction');ck('closed_payment_correction_blocked',st(g.advance_review(o,tok,bad)))
  a=x['advance'](r2)
  mt('old_refund_does_not_expand_cap',st(a)=='SEGMENTS_RECONCILED_REPORTED_ONLY' and a['remaining']['caps']['cash_remaining']==60000 and a['remaining']['prior_payment_refunds']==5000 and a['remaining']['lifetime']['cash']==35000,a)
  mt('external_salary_balance_only',not port(ss())['basis']['receipts'] and port(ss())['basis']['accounts']['wallet']['opening']==185000 and a['remaining']['caps']['cash_spent']==5000,a)
  mt('old_period_hash_unchanged',port(ss())['period_closures'][0]==closed)
  t[0]=clock(jan(11));base_len=len(port(ss())['basis_history'])
  a=x['advance'](request('jan-write',base_len,jan(11),account(135000,20000,'jan-write'),[pay(WRITE,50000,jan(10,15),'bank:jan-write')],[labor(WRITE,jan(10),jan(11),'work:jan-write')],[update(WRITE,'COMPLETE')]))
  mt('new_period_two_task_usage',st(a)=='SEGMENTS_RECONCILED_REPORTED_ONLY' and a['remaining']['caps']==dict(cash_spent=55000,time_spent=105,cash_remaining=10000,time_remaining=45) and not held(ss()),a)
  mt('dependency_proven_no_alert',a['remaining']['actual_dependency_alerts']==[])
  t[0]=clock(jan(12));a=x['advance'](request('jan-own-refund',len(port(ss())['basis_history']),jan(12),account(145000,20000,'jan-own-refund'),[refund(WRITE,10000,jan(11,30),'bank:own-refund','bank:jan-write')]))
  mt('same_period_refund_restores_budget',st(a)=='SEGMENTS_RECONCILED_REPORTED_ONLY' and a['remaining']['caps']['cash_spent']==45000 and a['remaining']['caps']['cash_remaining']==20000 and a['remaining']['lifetime']['cash']==75000,a)
  mt('progress_current_and_lifetime',st(g.progress(o,tok))=='PROGRESS_ONLY' and g.progress(o,tok)['progress']['resources']['caps']['cash_spent']==45000 and g.progress(o,tok)['progress']['resources']['lifetime']['cash']==75000)
  t[0]=clock(jan(12,15));bad=request('close-dec',len(port(ss())['basis_history']),jan(12,15),account(145000,20000,'reused'));ck('closing_identifier_nonreusable',st(g.advance_review(o,tok,bad)))
  # Current-period correction may revise current spend, not closed month; duplicate external receipt fails.
  bad=request('replay-external',len(port(ss())['basis_history']),jan(12,15),account(146000,20000,'bad-external'),external=[ext('DEPOSIT',receipt='bank:salary',account='wallet',minor=1000,at=jan(12,10))]);ck('external_receipt_replay',st(g.advance_review(o,tok,bad)))
  a=x['advance'](request('jan-correct',len(port(ss())['basis_history']),jan(12,15),account(146000,20000,'jan-correct'),[dict(kind='CORRECT_PAYMENT',bundle='writing',task='write',receipt='bank:jan-write',prior=1,minor=49000,scope=CORRECT_PAY,evidence='fiction')]))
  mt('current_period_correction',st(a)=='SEGMENTS_RECONCILED_REPORTED_ONLY' and a['remaining']['caps']['cash_spent']==44000 and a['remaining']['lifetime']['cash']==74000,a)
  # Second rollover retains previous closures and resets only new declared caps.
  t[0]=clock(jan2(0));ac=account(146000,20000,'boundary2');cl=request('close-jan',len(port(ss())['basis_history']),jan2(0),ac)
  bs=basis('jan2-budget',jan2(0),jan2(23),ac,25000,60,[[jan2(9),jan2(10)]],[HOLD])
  r3=dict(scope=CLOSE_SCOPE,closing=cl,external=[],next_basis=bs,carry=[])
  q=rr(r3);a=roll(q);mt('second_rollover',st(a)=='PERIOD_RECORDED_RESEARCH_ONLY' and a['result']['closed']['body']['caps']==dict(cash_spent=44000,time_spent=105,cash_remaining=21000,time_remaining=45) and a['result']['new_period']['caps']==dict(cash_spent=0,time_spent=0,cash_remaining=25000,time_remaining=60),a)
  p=port(ss());mt('closed_chain_and_restart',p['period_closures'][0]==closed and p['period_closures'][1]['body']['prior_closure']==closed['digest'] and Journal(x['path']).view(o,tok)==state())
  bad=ss();bad['portfolio']['period_closures'][0]['body']['caps']['cash_spent']=0
  try:period_caps(bad);v='BAD'
  except ValueError:v='UNKNOWN'
  ck('closed_chain_tamper',v)
 # A short new cap does not justify silently releasing a paid partial or in-progress plan.
 with TemporaryDirectory() as d:
  x=setup(d);x['t'][0]=clock(jan(0));r=closing(x,cap=40000,time=60);q=x['rollover'](r);a=x['roll'](q)
  mt('rollover_shortage_retains_commitments',st(a)=='PERIOD_RECORDED_RESEARCH_ONLY' and a['result']['new_period']['gaps']==dict(cash=15000,time=45) and sum(v['minor'] for v in held(x['ss']()))==55000,a)
  ck('replan_low_cap_infeasible',st(x['replan']('infeasible')))
 # Hard/unknown old deadline is preserved with null amendment, even across boundary.
 with TemporaryDirectory() as d:
  x=setup(d);x['t'][0]=clock(jan(0));r=closing(x);r['carry'][0]['window']=None;q=x['rollover'](r);a=x['roll'](q)
  ck('carry_without_deadline_extension',st(a));ck('old_deadline_blocks_new_witness',st(x['replan']('old-deadline')))
 # A partly used task survives two consecutive boundaries without new activity or a new identity.
 with TemporaryDirectory() as d:
  x=setup(d);x['t'][0]=clock(jan(0));r=closing(x);a=x['roll'](x['rollover'](r));assert st(a)=='PERIOD_RECORDED_RESEARCH_ONLY'
  first=deepcopy(port(x['ss']())['period_closures'][0]);original=deepcopy(port(x['ss']())['bundles']['reading']['original_placements'])
  x['t'][0]=clock(jan2(0));ac=account(165000,20000,'two-carries')
  b=basis('second-carry-budget',jan2(0),jan2(23),ac,80000,180,[[jan2(9),jan2(14)]],[HOLD],receipts=[{**REF,'at':None},{**SAL,'at':None}])
  r2=dict(scope=CLOSE_SCOPE,closing=request('close-unstarted-jan',len(port(x['ss']())['basis_history']),jan2(0),ac),external=[],next_basis=b,
      carry=[carry(READ,5000,45,jan2(9),jan2(12)),carry(WRITE,50000,60,jan2(10),jan2(14))])
  a=x['roll'](x['rollover'](r2));p=port(x['ss']())
  mt('same_task_across_three_periods',st(a)=='PERIOD_RECORDED_RESEARCH_ONLY' and p['period_closures'][0]==first and p['period_closures'][1]['body']['caps']['cash_spent']==0 and p['period_closures'][1]['body']['caps']['time_spent']==0 and len(p['period_windows'][uid(*READ)])==2 and p['bundles']['reading']['original_placements']==original and a['result']['new_period']['lifetime']==dict(cash=35000,minutes=165),a)
  mt('pending_survives_two_boundaries',len(p['basis']['receipts'])==2 and all(v['at'] is None for v in p['basis']['receipts']) and p['basis']['accounts']['wallet']['opening']==165000)
  q=x['replan']('third-period-replan');mt('third_period_joint_witness',st(q)=='REVIEW_REQUIRED' and [(v['task'],v['start']) for v in q['review']['placements']]==[('read',utcstamp(clock(jan2(9)))),('write',utcstamp(clock(jan2(10))))],q)
  fake=x['ss']();fake['portfolio']['period_windows'][uid(*READ)][1]['body']['prior']='0'*64
  try:edge_set19(fake,x['g'].snapshots(fake,x['o']));v='BAD'
  except ValueError:v='UNKNOWN'
  ck('window_revision_chain_tamper',v)
 # Explicit closure without prior usage or tasks initialized still uses independent caps.
 with TemporaryDirectory() as d:
  t=[clock(dec(9))];h=host(d,t);j=Journal(Path(d)/'journal.sqlite');o='new';tok=j.grant(o,True);g=PeriodHistory(h,j,owns_session=lambda *_:False)
  old=basis('first-empty',dec(9),jan(0),account(10000,0,'empty1'),10000,60,[[dec(10),dec(11)]])
  q=g.basis_review(o,tok,old,0);assert 'challenge' in q;assert st(g.basis_accept(o,tok,q['challenge'],q['digest'],BASIS))=='BASIS_RECORDED_ONLY'
  t[0]=clock(jan(0));ac=account(10000,0,'empty2');cl=request('close-empty',1,jan(0),ac)
  new=basis('second-empty',jan(0),jan2(0),ac,20000,120,[[jan(10),jan(11)]])
  q=g.rollover_review(o,tok,dict(scope=CLOSE_SCOPE,closing=cl,external=[],next_basis=new,carry=[]));a=g.rollover_accept(o,tok,q['challenge'],q['digest'],ROLLOVER) if 'challenge' in q else q
  mt('empty_first_epoch_close',st(a)=='PERIOD_RECORDED_RESEARCH_ONLY' and a['result']['new_period']['caps']['cash_remaining']==20000,a)
 # A proposed transfer can be explicitly dismissed; a commitment cannot.
 with TemporaryDirectory() as d:
  x=setup(d);x['t'][0]=clock(jan(0));s=x['ss']();r=closing(x);bad=deepcopy(r);bad['external'][-1]=ext('DISMISS_PROPOSED',ref=TR['id'])
  ck('cannot_dismiss_committed_transfer',st(x['rollover'](bad)))
  # Pure diagnostic: replace fixture's transfer kind from initial basis and both history records.
  for b in port(s)['basis_history']:
   for z in b['transfers']:z['kind']='PROPOSED_TRANSFER'
  port(s)['basis']['transfers'][0]['kind']='PROPOSED_TRANSFER'
  bad['closing']['accounts']=account(175000,10000,'boundary1');bad['next_basis']['accounts']=bad['closing']['accounts']
  fresh,out=rollover_transition(s,bad,x['t'][0],x['g'].snapshots(s,x['o']))
  mt('explicit_proposed_dismissal',out['new_basis']['accounts']['wallet']['opening']==175000 and not out['new_basis']['transfers'])
 # Revoked and expired rollover challenge.
 with TemporaryDirectory() as d:
  x=setup(d);x['t'][0]=clock(jan(0));r=closing(x);q=x['rollover'](r);assert st(q)=='REVIEW_REQUIRED';x['mono'][0]=100000
  ck('roll_expired',st(x['roll'](q)))
  q=x['rollover'](r);assert st(q)=='REVIEW_REQUIRED';x['j'].revoke(x['o'],x['tok'],True)
  ck('roll_revoked',st(x['roll'](q)))
 out=dict(classification='PUBLIC_AUTHORED_DEVELOPMENT_ONLY',count=len(rows),matches=sum(v['pass_'] for v in rows),rows=rows)
 (ROOT/'integration_results.json').write_text(json.dumps(out,ensure_ascii=False,indent=2));print(json.dumps({k:v for k,v in out.items() if k!='rows'}|{'failures':[v for v in rows if not v['pass_']]},ensure_ascii=False,indent=2))
 assert set(exp)=={v['id'] for v in rows} and out['count']==out['matches']
if __name__=='__main__':main()
