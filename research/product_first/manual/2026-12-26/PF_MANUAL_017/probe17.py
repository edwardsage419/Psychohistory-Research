from segments import *
from probe15 import NOW,basis,ts
from probe13 import host,start,B,Q
from native_replay import binding
from tempfile import TemporaryDirectory
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
ROOT=Path(__file__).parent
def st(x):return x['status']
def main():
 exp=json.loads((ROOT/'contract_cases.json').read_text())['cases'];rows=[]
 def ck(k,v,detail=None):rows.append(dict(id=k,expected=exp[k],actual=v,pass_=exp[k]==v,detail=detail))
 def match(k,test,detail=None):ck(k,'MATCH' if test else 'BAD',detail)
 def fail_pure(s,r,at,reason=None):
  try:advance(s,r,at);return 'BAD'
  except (ValueError,TypeError,KeyError,AttributeError,IndexError,OverflowError) as e:return 'UNKNOWN' if reason is None or str(e)==reason else str(e)
 def setup(d,which=SegmentHistory,cap=90000,opening=100000,pending=True,with_joint=True):
  t=[NOW];h=host(d,t);path=Path(d)/'journal.sqlite';j=Journal(path);owner='fixture';tok=j.grant(owner,True);oth=j.grant('other',True);owners={}
  owns=lambda w,b:owners.get((b['session_id'],b['session_instance']))==w
  mono=[0.0];g=which(h,j,owns_session=owns,mono=lambda:mono[0])
  def state():return j.view(owner,tok)
  def ss():return state()['state']
  def save(r,choice='甲',text=B+Q):
   v=start(h,text);b=binding(v);owners[b['session_id'],b['session_instance']]=owner
   q=g.select_review(owner,tok,r,0,b,choice,SAVE);assert st(q)=='REVIEW_REQUIRED',q
   a=g.select_accept(owner,tok,q['challenge'],q['digest'],SAVE);assert st(a)=='SAVED_FORECAST_ONLY',a
   return b
  def entry(r,l='阅读',c='read'):return dict(record=r,revision=1,tasks={l:c},accounts={'A':'wallet'},events={},scope=NEW_SCOPE)
  def action(q,func,a,gg=None,token=tok,who=owner,dig=None):
   if 'challenge' not in q:return q
   return getattr(gg or g,func)(who,token,q['challenge'],dig or q['digest'],a)
  def pr(bundle,entries,gg=None):return (gg or g).portfolio_review(owner,tok,bundle,entries)
  def pa(q,gg=None):return action(q,'portfolio_accept',RESERVE,gg)
  def req(id,amount,cash=(),work=(),updates=(),at=None,prior=None,accounts=None):
   p=port(ss());return dict(id=id,prior=len(p['basis_history']) if prior is None else prior,as_of=utcstamp(t[0]) if at is None else at,scope=WINDOW,
    accounts=accounts if accounts is not None else {'wallet':dict(opening=amount,reserve=0,basis='snapshot-'+id,currency='CNY')},cash=list(cash),work=list(work),updates=list(updates))
  def rev(r,gg=None):return (gg or g).advance_review(owner,tok,r)
  def acc(q,a=ADVANCE,gg=None,**kw):return action(q,'advance_accept',a,gg,**kw)
  save('a',text=B.replace('今天10点到15点','今天10点到13点')+Q)
  save('alias',text=B.replace('今天10点到15点','今天10点到13点')+Q)
  save('write','乙',B.replace('今天10点到15点','今天13点到15点')+Q)
  tiny=B.replace('阅读要400人民币和3小时','阅读要50人民币和15分钟').replace('今天10点到15点','今天12点45分到13点')+Q
  save('next',text=tiny);save('reuse',text=tiny)
  b=basis(opening,cashcap=cap,receipts=[dict(id='pending:refund',account='wallet',minor=5000,at=ts(10),kind='PENDING_EXTERNAL_RECEIPT')] if pending else [])
  q=g.basis_review(owner,tok,b,0);assert st(action(q,'basis_accept',BASIS))=='BASIS_RECORDED_ONLY',q
  entries=[entry('a'),entry('alias')]+([entry('write','写作','write')] if with_joint else [])
  q=pr('joint',entries);assert st(q)=='REVIEW_REQUIRED',q
  assert st(pa(q))=='RESEARCH_RESERVED_ONLY'
  return locals()
 def pay(id,amount,at,bundle='joint',task='read',account='wallet'):
  return dict(kind='PAY',bundle=bundle,task=task,receipt=id,account=account,minor=amount,at=at,scope=PAID,evidence='synthetic-payment')
 def refund(id,amount,at,root='bank:p1',pending=None,bundle='joint',task='read'):
  return dict(kind='REFUND',bundle=bundle,task=task,receipt=id,account='wallet',minor=amount,at=at,scope=REFUND,evidence='synthetic-refund',ref_payment=root,pending_id=pending)
 def work(id,a,z,bundle='joint',task='read'):
  return dict(bundle=bundle,task=task,segment=id,start=a,end=z,scope=WORK,evidence='synthetic-work')
 def part(minor,mins,a=None,z=None,bundle='joint',task='read'):
  return dict(bundle=bundle,task=task,status='PARTIAL',scope=PART,evidence='synthetic-remaining',remaining=dict(minor=minor,minutes=mins,schedule='UNSCHEDULED' if a is None else 'SCHEDULED',start=a,end=z))
 def terminal(status='COMPLETE',bundle='joint',task='read'):
  return dict(bundle=bundle,task=task,status=status,scope=DONE if status=='COMPLETE' else STOP,evidence='synthetic-terminal',remaining=None)
 def corr(id,amount,prior=1,bundle='joint',task='read'):
  return dict(kind='CORRECT_PAYMENT',bundle=bundle,task=task,receipt=id,minor=amount,prior=prior,scope=CORRECT_PAY,evidence='synthetic-correction')
 with TemporaryDirectory() as d:
  x=setup(d);g=x['g'];ss=x['ss'];state=x['state'];req=x['req'];rev=x['rev'];acc=x['acc'];pr=x['pr'];pa=x['pa'];entry=x['entry'];t=x['t'];tok=x['tok'];j=x['j'];owner=x['owner'];oth=x['oth'];action=x['action']
  v=g.progress(owner,tok);match('progress_before_settlement',v['status']=='PROGRESS_ONLY' and v['progress']['caps'] is None)
  original=deepcopy(held(ss()));frozen=deepcopy({k:v['versions'][0]['forecast'] for k,v in ss()['records'].items()})
  t[0]=clock(ts(11))
  p1=pay('bank:p1',10000,ts(10));w1=work('w1',ts(10),ts(11));u1=part(30000,120,ts(11),ts(13))
  r=req('first',90000,[p1],[w1],[u1]);before=state();z=rev(r)
  match('preview_no_write',st(z)=='REVIEW_REQUIRED' and state()==before,z.get('reason'))
  ck('wrong_action',st(acc(z,'execute payment')));ck('wrong_digest',st(acc(z,dig='0'*64)));ck('foreign_owner',st(acc(z,token=oth,who='other')))
  ck('unknown_scope',st(rev({**r,'scope':'pending'})));ck('stale_basis',st(rev({**r,'prior':0})))
  ck('bad_balance',st(rev(req('bad',100000,[p1],[w1],[u1]))))
  ck('cash_without_update',st(rev(req('bad',90000,[p1],[w1],[]))))
  ck('missing_remaining',st(rev(req('bad',90000,[p1],[w1],[{**u1,'remaining':None}]))))
  ck('pending_not_cash',st(rev(req('bad',95000,[p1],[w1],[u1]))))
  ck('receipt_id_collision',st(rev(req('bad',90000,[{**p1,'receipt':'pending:refund'}],[w1],[u1]))))
  with j.tx(True) as db:db.execute("CREATE TRIGGER fail_advance BEFORE INSERT ON events BEGIN SELECT RAISE(ABORT,'fault'); END")
  match('fault_atomic',st(acc(z))=='UNKNOWN' and state()==before)
  with j.tx(True) as db:db.execute('DROP TRIGGER fail_advance')
  out=acc(z);assert st(out)=='SEGMENTS_RECONCILED_REPORTED_ONLY',out
  p=port(ss());l=p['segment_log'];reg=registry(p)
  match('first_partial_accepted',out['remaining']['caps']==dict(cash_spent=10000,time_spent=60,cash_remaining=80000,time_remaining=240) and reg['items'][taskkey('joint','read')]['versions'][-1]['kind']=='PARTIAL')
  match('shared_task_once',len(l['payments'])==len(l['work'])==len(reg['items'])==1 and bytask(l,taskkey('joint','read'))['minor']==10000)
  match('old_holds_not_erased',[(q['task'],q['minor'],q['minutes']) for q in held(ss())]==[('read',30000,120),('write',50000,120)] and p['bundles']['joint']['original_placements']==original)
  match('no_actual_authority',out['authority']=='NONE' and not out['execution'] and not out['resource_ledger_write'])
  oldstate=state();draft=g.draft_report(owner,tok,'阅读，本次已付100元，退款50元未到账')
  match('authenticated_draft_readonly',draft['status']=='DRAFT_ONLY' and draft['target']['task']=='read' and len(draft['fields'])==2 and draft['conditional']['gross_paid_if_confirmed']==20000 and draft['conditional']['refund_claim']['available_increment']==0 and oldstate==state())
  match('draft_source_binding',draft['journal_generation']==oldstate['generation'] and draft['basis_hash']==hashval(port(oldstate['state'])['basis']) and draft['source_hash']==hashval('阅读，本次已付100元，退款50元未到账'))
  ck('draft_wrong_owner',st(g.draft_report(owner,oth,'阅读，本次已付100元')))
  ck('replay',st(acc(z)));ck('cannot_cancel_partial',st(g.cancel_review(owner,tok,'joint')))
  ck('cannot_reactivate_partial',st(pr('reuse',[entry('reuse')])))
  ck('ordinary_basis_reset',st(g.basis_review(owner,tok,basis(100000,id='reset',opening_source='reset-src',asof=ts(11)),2)))
  ck('old_gateway_protocol_blocked',st(g.settle_review(owner,tok,{})))
  z=g.feedback_review(owner,tok,'a',1,0,'add','reported-progress',dict(minor=10000,minutes=60,score=None,score_metric=None),utcstamp(t[0]),'fiction')
  b=state();a=action(z,'feedback_accept',REPORT)
  match('ordinary_feedback_not_settlement',st(a)=='SAVED_REPORTED_FEEDBACK_ONLY' and port(ss())==port(b['state']))
  t[0]=clock(ts(11,30));p2=pay('bank:p2',15000,ts(11,15));w2=work('w2',ts(11),ts(11,30));u2=part(15000,90,ts(11,30),ts(13))
  r2=req('second',75000,[p2],[w2],[u2])
  ck('stale_partial_hold',st(rev(req('bad',90000))))
  ck('duplicate_payment',st(rev(req('bad',75000,[{**p2,'receipt':'bank:p1'}],[w2],[u2]))))
  ck('duplicate_work',st(rev(req('bad',75000,[p2],[{**w2,'segment':'w1'}],[u2]))))
  ck('overlap_work',st(rev(req('bad',75000,[p2],[w2,work('w3',ts(11,15),ts(11,30))],[u2]))))
  ck('calendar_duration_scope',st(rev(req('bad',75000,[p2],[{**w2,'scope':'ELAPSED_CALENDAR_TIME'}],[u2]))))
  ck('wrong_account',st(rev(req('bad',75000,[{**p2,'account':'else'}],[w2],[u2]))))
  out=acc(rev(r2));match('second_installment',st(out)=='SEGMENTS_RECONCILED_REPORTED_ONLY' and out['remaining']['caps']['cash_spent']==25000 and out['remaining']['caps']['time_spent']==90,out.get('reason'))
  t[0]=clock(ts(12));rf=refund('bank:r1',5000,ts(11,45),pending='pending:refund');w3=work('w3',ts(11,30),ts(12));u3=part(15000,60,ts(12),ts(13))
  ck('wrong_refund_parent',st(rev(req('bad',80000,[{**rf,'ref_payment':'bank:none'}],[w3],[u3]))))
  ck('refund_above_payment',st(rev(req('bad',90000,[{**rf,'minor':15000,'pending_id':None}],[w3],[u3]))))
  ck('refund_pending_mismatch',st(rev(req('bad',79000,[{**rf,'minor':4000}],[w3],[u3]))))
  ck('refund_unconfirmed',st(rev(req('bad',80000,[{**rf,'scope':'PROMISED_REFUND'}],[w3],[u3]))))
  out=acc(rev(req('third',80000,[rf],[w3],[u3])));assert st(out)=='SEGMENTS_RECONCILED_REPORTED_ONLY',out
  match('refund_confirmed',out['remaining']['caps']['cash_spent']==20000 and out['remaining']['cash_delta']=={'wallet':5000})
  match('pending_removed_once',out['remaining']['settled_pending_ids']==['pending:refund'] and not port(ss())['basis']['receipts'])
  match('remaining_independent_of_paid',next(q for q in held(ss()) if q['task']=='read')['minor']==15000 and out['remaining']['caps']['cash_remaining']==70000)
  ck('duplicate_refund',st(rev(req('bad',85000,[{**rf,'at':ts(12),'pending_id':None}],[],[]))))
  ck('correction_below_refunds',st(rev(req('bad',86000,[corr('bank:p1',4000)]))))
  b=state();v=g.progress(owner,tok);row=next(q for q in v['progress']['tasks'] if q['task']=='read')
  match('partial_progress_view',row['reported']==dict(gross_paid=25000,refunded=5000,minor=20000,minutes=120) and row['status']=='PARTIAL' and row['remaining']['minutes']==60)
  match('progress_readonly',state()==b)
  t[0]=clock(ts(12,30));p3=pay('bank:p3',15000,ts(12,15));w4=work('w4',ts(12),ts(12,30))
  out=acc(rev(req('fourth',65000,[p3],[w4],[terminal()])));assert st(out)=='SEGMENTS_RECONCILED_REPORTED_ONLY',out
  match('complete_multiple_segments',out['remaining']['caps']==dict(cash_spent=35000,time_spent=150,cash_remaining=55000,time_remaining=150) and len(held(ss()))==1)
  match('forecast_immutable',all(ss()['records'][k]['versions'][0]['forecast']==f for k,f in frozen.items()))
  q=pr('next',[entry('next','阅读','new-read')]);ck('new_plan_uses_only_residual',st(q),q.get('reason'));ck('reserve_new_plan',st(pa(q)))
  q=rev(req('correct',60000,[corr('bank:p2',20000)]));out=acc(q)
  match('correction_after_completion',st(out)=='SEGMENTS_RECONCILED_REPORTED_ONLY' and out['remaining']['cash_delta']=={'wallet':-5000} and out['remaining']['caps']['cash_spent']==40000,out)
  ck('correction_replay',st(acc(q)))
  match('recovery_after_correction',out['remaining']['gaps']['cash']==5000 and out['remaining']['recovery']['status']=='OPTIONS_ONLY')
  v=g.progress(owner,tok);row=next(q for q in v['progress']['records'] if q['record']=='a')
  match('ordinary_feedback_diff_kept',row['possible_report_differences']==dict(gross_paid_delta=35000,net_paid_delta=30000,labor_delta=90))
  match('restart_state',Journal(x['path']).view(owner,tok)==state())
  g2=SegmentHistory(x['h'],Journal(x['path']),owns_session=x['owns'],mono=lambda:x['mono'][0])
  q=rev(req('race1',60000));q2=rev(req('race2',60000),g2)
  with ThreadPoolExecutor(max_workers=2) as pool:out=list(pool.map(lambda y:st(acc(y[0],gg=y[1])),[(q,g),(q2,g2)]))
  match('stale_review_race',sorted(out)==['SEGMENTS_RECONCILED_REPORTED_ONLY','UNKNOWN'],out)
  q=rev(req('expired',60000));x['mono'][0]=120.;ck('expired_review',st(acc(q)))
  q=rev(req('revoked',60000));j.revoke(owner,tok,True);ck('revoked_review',st(acc(q)))
 with TemporaryDirectory() as d:
  x=setup(d,with_joint=False);g=x['g'];ss=x['ss'];req=x['req'];rev=x['rev'];acc=x['acc'];t=x['t'];pr=x['pr'];entry=x['entry']
  # Prepayment independent of labor; explicitly reserve remainder.
  t[0]=clock(ts(9,30));out=acc(rev(req('prepay',90000,[pay('bank:pre',10000,ts(9,15))],[],[part(30000,180,ts(10),ts(13))])))
  match('prepay_no_labor',st(out)=='SEGMENTS_RECONCILED_REPORTED_ONLY' and out['remaining']['caps']['time_spent']==0)
  t[0]=clock(ts(12,30));out=acc(rev(req('unscheduled',90000,[],[work('late',ts(10),ts(12,30))],[part(50000,90)])))
  match('unscheduled_actual_persists',st(out)=='SEGMENTS_RECONCILED_REPORTED_ONLY' and out['remaining']['status']=='REPLAN_REQUIRED' and out['remaining']['caps']['time_spent']==150,out)
  ck('unscheduled_blocks_new',st(pr('new',[entry('next','阅读','new-read')])))
  match('no_fake_schedule',out['remaining']['held'][0]['start'] is None and out['remaining']['held'][0]['end'] is None and out['remaining']['held'][0]['minor']==50000)
  t[0]=clock(ts(12,45));out=acc(rev(req('refresh',90000)))
  match('empty_window_preserves_unscheduled',st(out)=='SEGMENTS_RECONCILED_REPORTED_ONLY' and out['remaining']['status']=='REPLAN_REQUIRED' and out['remaining']['held'][0]['minor']==50000)
  ck('new_period_rejected',st(rev(req('nextperiod',90000,at=ts(15)))))
  ck('release_claim_requires_scope',st(rev(req('bad',90000,updates=[{**terminal('STOPPED'),'scope':'STOP'}]))))
  out=acc(rev(req('stop',90000,updates=[terminal('STOPPED')])))
  match('stop_with_sunk_cost',st(out)=='SEGMENTS_RECONCILED_REPORTED_ONLY' and not held(ss()) and out['remaining']['caps']['cash_spent']==10000 and out['remaining']['caps']['time_spent']==150)
  ck('terminal_reactivation',st(rev(req('bad',90000,updates=[part(100,15)]))))
 with TemporaryDirectory() as d:
  x=setup(d,with_joint=False);g=x['g'];ss=x['ss'];req=x['req'];rev=x['rev'];acc=x['acc'];t=x['t']
  t[0]=clock(ts(11));out=acc(rev(req('partialwork',100000,[],[work('work-only',ts(10),ts(11))],[part(95000,120,ts(11),ts(13))])))
  match('work_only_partial',st(out)=='SEGMENTS_RECONCILED_REPORTED_ONLY' and out['remaining']['caps']['cash_spent']==0 and out['remaining']['caps']['time_spent']==60)
  match('partial_protected_recovery',out['remaining']['status']=='OVERCOMMITTED' and out['remaining']['recovery']['status']=='NO_RECOVERY_BY_DEFERRAL' and out['remaining']['recovery']['protected_partial_bundles']==['joint'])
 with TemporaryDirectory() as d:
  x=setup(d,which=SettlementHistory,with_joint=False);g=x['g'];ss=x['ss'];j=x['j'];t=x['t'];owner=x['owner'];tok=x['tok'];req=x['req'];action=x['action']
  t[0]=clock(ts(12));e=dict(kind='COMPLETE',bundle='joint',task='read',minor=35000,account='wallet',receipt='old:payment',paid_at=ts(10),start=ts(10),end=ts(12),scope=WORK_SCOPE,evidence='legacy')
  r=dict(id='legacy',prior=1,as_of=ts(12),scope=EXACT_SCOPE,accounts={'wallet':dict(opening=65000,reserve=0,basis='legacy-source',currency='CNY')},events=[e])
  a=action(g.settle_review(owner,tok,r),'settle_accept',RECONCILE);assert st(a)=='RECONCILED_REPORTED_ONLY',a
  prior=deepcopy(ss()['records']['a']['versions'][0]['forecast']);t[0]=clock(ts(12,30))
  f=SegmentHistory(x['h'],Journal(x['path']),owns_session=x['owns'])
  r=req('import',70000,[refund('new:refund',5000,ts(12,15),root='old:payment',pending='pending:refund')])
  z=f.advance_review(owner,tok,r);a=action(z,'advance_accept',ADVANCE,f)
  match('legacy_migration_refund',st(a)=='SEGMENTS_RECONCILED_REPORTED_ONLY' and a['remaining']['caps']['cash_spent']==30000 and a['remaining']['caps']['time_spent']==120,a)
  match('legacy_forecast_preserved',ss()['records']['a']['versions'][0]['forecast']==prior)
  ck('legacy_old_protocol_blocked',st(f.settle_review(owner,tok,{})))
 with TemporaryDirectory() as d:
  x=setup(d);ss=x['ss'];req=x['req'];rev=x['rev'];t=x['t'];acc=x['acc'];t[0]=clock(ts(11))
  p=pay('bank:big',110000,ts(10));rf=refund('bank:recovery',20000,ts(10,30),root='bank:big')
  r=req('prefix',10000,[rf,p],[],[part(0,180,ts(10),ts(13))])
  ck('prefix_negative',fail_pure(ss(),r,t[0],'cash_prefix_negative'))
  r=req('prefixok',90000,[refund('bank:returned',10000,ts(10,30),root='bank:pay'),pay('bank:pay',20000,ts(10))],[work('w',ts(10),ts(11))],[part(30000,120,ts(11),ts(13))])
  out=acc(rev(r));match('same_window_refund_order',st(out)=='SEGMENTS_RECONCILED_REPORTED_ONLY' and out['remaining']['caps']['cash_spent']==10000,out)
  ck('stop_partial_dependency',st(rev(req('stop',90000,updates=[terminal('STOPPED')]))))
  two=deepcopy(ss());p2=port(two);p2['basis']['accounts']['second']=dict(opening=1000,reserve=0,basis='sec',currency='CNY')
  rr=req('net',90000,accounts={'wallet':dict(opening=91000,reserve=0,basis='neww',currency='CNY'),'second':dict(opening=0,reserve=0,basis='news',currency='CNY')})
  ck('no_cross_account_netting',fail_pure(two,rr,t[0],'reported_opening_does_not_reconcile'))
  due=deepcopy(ss());port(due)['basis']['due']=[dict(id='due',account='wallet',minor=1,at=ts(11),scope='UNHELD_MANDATORY_DEBIT')]
  ck('exact_boundary_external_due',fail_pure(due,req('due',90000),t[0],'elapsed_external_obligation_requires_reconciliation'))
 result=dict(classification='PUBLIC_AUTHORED_DEVELOPMENT_ONLY',count=len(rows),matches=sum(q['pass_'] for q in rows),rows=rows)
 (ROOT/'integration_results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2));print(json.dumps({k:v for k,v in result.items() if k!='rows'}|{'failures':[q for q in rows if not q['pass_']]},ensure_ascii=False,indent=2))
 assert set(exp)=={q['id'] for q in rows},(set(exp)-{q['id'] for q in rows},{q['id'] for q in rows}-set(exp))
 assert result['count']==result['matches']
if __name__=='__main__':main()
