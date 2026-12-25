from settlement import *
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
 def check(k,v,detail=None):rows.append(dict(id=k,expected=exp[k],actual=v,pass_=exp[k]==v,detail=detail))
 def match(k,test,detail=None):check(k,'MATCH' if test else 'BAD',detail)
 with TemporaryDirectory() as d:
  t=[NOW];h=host(d,t);path=Path(d)/'journal.sqlite';j=Journal(path);owner='fixture';tok=j.grant(owner,True);oth=j.grant('other',True);owners={}
  owns=lambda w,b:owners.get((b['session_id'],b['session_instance']))==w
  g=SettlementHistory(h,j,owns_session=owns)
  def state():return j.view(owner,tok)
  def ss():return state()['state']
  def save(r,choice='甲',text=B+Q):
   v=start(h,text);b=binding(v);owners[b['session_id'],b['session_instance']]=owner
   q=g.select_review(owner,tok,r,0,b,choice,SAVE);assert st(q)=='REVIEW_REQUIRED',q
   out=g.select_accept(owner,tok,q['challenge'],q['digest'],SAVE);assert st(out)=='SAVED_FORECAST_ONLY',out
   return b
  def entry(r,l='阅读',c='read'):return dict(record=r,revision=1,tasks={l:c},accounts={'A':'wallet'},events={},scope=NEW_SCOPE)
  def action(q,func,a,gg=g,token=tok,who=owner,dig=None):
   if 'challenge' not in q:return q
   return getattr(gg,func)(who,token,q['challenge'],dig or q['digest'],a)
  def srev(r,gg=g):return gg.settle_review(owner,tok,r)
  def sac(q,a=RECONCILE,gg=g,**kw):return action(q,'settle_accept',a,gg=gg,**kw)
  def pr(bundle,entries,gg=g):return gg.portfolio_review(owner,tok,bundle,entries)
  def pa(q,gg=g):return action(q,'portfolio_accept',RESERVE,gg)
  read=save('a',text=B.replace('今天10点到15点','今天10点到13点')+Q)
  save('alias',text=B.replace('今天10点到15点','今天10点到13点')+Q)
  save('write','乙',B.replace('今天10点到15点','今天13点到15点')+Q)
  tiny=B.replace('阅读要400人民币和3小时','阅读要50人民币和1小时').replace('今天10点到15点','今天12点到13点')+Q
  # 12:30 is after original first start; choose a 12:00 cutoff for recalculation and
  # schedule the new task at 12:00 by saving a source whose release is 12:15.
  tiny=tiny.replace('和1小时','和半小时').replace('今天12点到13点','今天12点15分到13点')
  # Native parser supports explicit minutes; use that deterministic wording.
  tiny=tiny.replace('和半小时','和30分钟')
  save('next',text=tiny)
  save('reuse',text=tiny)
  save('small','甲',B.replace('阅读要400人民币和3小时','阅读要10人民币和30分钟').replace('今天10点到15点','今天14点到15点')+Q)
  pending=[dict(id='synthetic:pending',account='wallet',minor=20000,at=ts(10),kind='PENDING_EXTERNAL_RECEIPT')]
  b=basis(100000,receipts=pending,cashcap=90000);q=g.basis_review(owner,tok,b,0);assert st(action(q,'basis_accept',BASIS))=='BASIS_RECORDED_ONLY',q
  joint=[entry('a'),entry('alias'),entry('write','写作','write')]
  q=pr('joint',joint);assert st(q)=='REVIEW_REQUIRED',q
  assert st(pa(q))=='RESEARCH_RESERVED_ONLY'
  frozen=deepcopy({k:v['versions'][0]['forecast'] for k,v in ss()['records'].items()});original=deepcopy(held(ss()))
  t[0]=clock(ts(12))
  # Mere reported actual feedback must not change reservations or balance.
  q=g.feedback_review(owner,tok,'a',1,0,'add','observation',dict(minor=35000,minutes=120,score=None,score_metric=None),utcstamp(t[0]),'fictional')
  match('feedback_not_settlement',st(action(q,'feedback_accept',REPORT))=='SAVED_REPORTED_FEEDBACK_ONLY' and len(held(ss()))==2 and port(ss())['basis']['accounts']['wallet']['opening']==100000)
  def req(id,amount,events,prior=None,at=None,accounts=None):
   p=port(ss());return dict(id=id,prior=len(p['basis_history']) if prior is None else prior,as_of=utcstamp(t[0]) if at is None else at,scope=EXACT_SCOPE,
    accounts=accounts or {'wallet':dict(opening=amount,reserve=0,basis='snapshot-'+id,currency='CNY')},events=events)
  def complete(task='read',bundle='joint',amount=35000,receipt='synthetic:read',a=ts(10),z=ts(12),paid=ts(10)):
   return dict(kind='COMPLETE',bundle=bundle,task=task,account='wallet',minor=amount,receipt=receipt,paid_at=paid,start=a,end=z,scope=WORK_SCOPE,evidence='declared-fixture')
  def unused(bundle,task):return dict(kind='UNUSED',bundle=bundle,task=task,scope=NO_USE,evidence='declared-no-use')
  def corr(amount=40000,receipt='synthetic:read',prior=1):
   return dict(kind='CORRECT_DEBIT',bundle='joint',task='read',prior=prior,receipt=receipt,minor=amount,evidence='declared-correction',scope=CORRECTION)
  r=req('settle1',65000,[complete()]);before=state();q=srev(r);check('settle_readonly',st(q) if state()==before else 'WROTE',q.get('reason'))
  check('missing_scope',st(srev({**r,'scope':'unknown'})))
  check('wrong_action',st(sac(q,'pay now')));check('wrong_digest',st(sac(q,dig='0'*64)))
  check('other_owner',st(sac(q,token=oth,who='other')))
  check('stale_prior',st(srev({**r,'prior':0})))
  check('duplicate_window',st(srev({**r,'id':'basis1'})))
  check('opening_not_reconciled',st(srev(req('bad',90000,[complete()]))))
  check('receipt_alias',st(srev(req('bad',65000,[complete(receipt='synthetic:pending')]))))
  check('wrong_account',st(srev(req('bad',65000,[{**complete(),'account':'other'}]))))
  check('time_scope_unknown',st(srev(req('bad',65000,[{**complete(),'scope':'CALENDAR_ELAPSED_ONLY'}]))))
  check('partial_task_unknown',st(srev(req('bad',65000,[{**complete(),'kind':'PARTIAL'}]))))
  check('unpaid_remainder_explicit',st(srev({**r,'scope':'COMPLETE_ONLY'})))
  overlap_req=req('overlap',15000,[complete(z=ts(13,30)),complete('write',amount=50000,receipt='synthetic:write',a=ts(13),z=ts(14),paid=ts(13))],at=ts(14))
  try:transition(ss(),overlap_req,clock(ts(14)));value='BAD'
  except ValueError as e:value='UNKNOWN' if str(e)=='overlapping_actual_labor' else str(e)
  check('overlap_actual',value)
  # Pure negative fixture: existing future obligations reaching the new cutoff.
  invalid=deepcopy(ss());invalid['portfolio']['basis']['due']=[dict(id='due1',account='wallet',minor=100,at=ts(11),scope='UNHELD_MANDATORY_DEBIT')]
  try:transition(invalid,r,t[0]);value='BAD'
  except ValueError:value='UNKNOWN'
  check('elapsed_external',value)
  invalid['portfolio']['basis']['due'][0]['at']=ts(12)
  try:transition(invalid,r,t[0]);value='BAD'
  except ValueError:value='UNKNOWN'
  check('external_due_exact_cutoff',value)
  check('early_execution_requires_dependency',st(srev(req('early',80000,[complete('write',amount=20000,receipt='synthetic:early',a=ts(11),z=ts(12))]))))
  check('stale_source_identity',st(srev({**r,'accounts':{'wallet':dict(opening=65000,reserve=0,basis='source1',currency='CNY')}})))
  check('future_cutoff',st(srev({**r,'as_of':ts(12,15)})))
  check('no_account_coverage',st(srev({**r,'accounts':{}})))
  with j.tx(True) as db:db.execute("CREATE TRIGGER fail_settle BEFORE INSERT ON events BEGIN SELECT RAISE(ABORT,'fault'); END")
  match('fault_atomic',st(sac(q))=='UNKNOWN' and state()==before)
  with j.tx(True) as db:db.execute('DROP TRIGGER fail_settle')
  out=sac(q);assert st(out)=='RECONCILED_REPORTED_ONLY',out
  p=port(ss());reg=registry(p)
  match('complete_shared_once',len(reg['items'])==1 and len(reg['receipts'])==1 and reg['windows'][-1]['debits']=={'wallet':35000})
  match('original_forecasts_frozen',all(ss()['records'][k]['versions'][0]['forecast']==v for k,v in frozen.items()))
  match('remaining_hold',len(held(ss()))==1 and held(ss())[0]['task']=='write' and p['bundles']['joint']['original_placements']==original)
  match('cap_net_usage',out['remaining']['caps']==dict(cash_spent=35000,time_spent=120,cash_remaining=55000,time_remaining=180),out['remaining']['caps'])
  match('pending_receipt_excluded',p['basis']['receipts'][0]['at'] is None and out['remaining']['account_margin']=={'wallet':15000})
  match('no_real_authority',out['authority']=='NONE' and not out['execution'] and not out['resource_ledger_write'])
  check('retry_nonce',st(sac(q)))
  check('malformed_task_mapping',st(pr('malformed',[{**entry('reuse'),'tasks':None}])))
  check('terminal_task_reuse',st(pr('reused',[entry('reuse')])))
  check('ordinary_basis_reset',st(g.basis_review(owner,tok,basis(90000,'badreset','new',asof=ts(12)),2)))
  check('ordinary_cancel_partial',st(g.cancel_review(owner,tok,'joint')))
  check('original_revision_block',st(g.select_review(owner,tok,'a',1,read,'乙',REPLACE)))
  z=pr('new',[entry('next','阅读','new-read')]);check('recovered_new_plan',st(z),z.get('reason'))
  check('reserve_new_plan',st(pa(z)))
  match('restart_state',Journal(path).view(owner,tok)==state())
  # A valid new task and observation window with the old receipt ID reused.
  tdup=clock(ts(12,45));rdup=req('duplicate',65000,[complete('new-read','new',0,'synthetic:read',ts(12,15),ts(12,45),ts(12,15))],at=ts(12,45))
  try:transition(ss(),rdup,tdup);v='BAD'
  except ValueError as e:v='UNKNOWN' if str(e)=='duplicate_or_unscoped_economic_identity' else str(e)
  check('duplicate_receipt_other_task',v)
  check('correction_receipt_mismatch',st(srev(req('bad',60000,[corr(receipt='synthetic:other')]))))
  check('correction_wrong_prior',st(srev(req('bad',60000,[corr(prior=2)]))))
  check('correction_opening_mismatch',st(srev(req('bad',65000,[corr()]))))
  r2=req('correct1',60000,[corr()]);q2=srev(r2);check('correction_review',st(q2),q2.get('reason'))
  out=sac(q2);match('correction_commit',st(out)=='RECONCILED_REPORTED_ONLY' and out['remaining']['debits']=={'wallet':5000},out)
  vals=next(iter(registry(port(ss()))['items'].values()))['versions']
  match('correction_old_version',[v['minor'] for v in vals]==[35000,40000] and vals[-1]['previous_hash']==hashval(vals[0]))
  check('correction_replay',st(sac(q2)))
  oldstate=state();v=g.progress(owner,tok);match('progress_no_write',st(v)=='PROGRESS_ONLY' and state()==oldstate)
  rec=next(x for x in v['progress']['bundles'] if x['bundle']=='joint')['records'];match('progress_conflict',next(x for x in rec if x['record']=='a')['aggregate_report_conflict_fields']==['minor'])
  check('progress_other_owner',st(g.progress(owner,oth)))
  match('after_correct_cap_conflict',out['remaining']['status']=='OVERCOMMITTED' and out['remaining']['gaps']['cash']==5000)
  match('recovery_options',out['remaining']['recovery']['status']=='OPTIONS_ONLY' and {tuple(v['defer']) for v in out['remaining']['recovery']['options']}=={('joint',),('new',)})
  match('recovery_no_auto_release',len(held(ss()))==2)
  r3=req('overrun',5000,[corr(95000,prior=2)]);out=sac(srev(r3))
  match('overrun_accepted',st(out)=='RECONCILED_REPORTED_ONLY' and out['remaining']['status']=='OVERCOMMITTED' and out['remaining']['caps']['cash_remaining']==-5000,out)
  match('recovery_impossible',out['remaining']['recovery']['status']=='NO_RECOVERY_BY_DEFERRAL')
  # New-plan guard now operates on actual persisted deficit, even at zero prospective cost.
  check('overrun_blocks_new',st(pr('small',[entry('small','阅读','small-read')])))
  t[0]=clock(ts(14))
  check('unresolved_elapsed',st(srev(req('unresolved',5000,[]))))
  # Cancel one of two tasks in one bundle only if all other remaining tasks resolved.
  pure=deepcopy(ss());orig=port(pure)['bundles']['joint'];orig['placements'].append({**orig['placements'][0],'task':'another','minor':0,'minutes':15,'start':ts(14),'end':ts(14,15)})
  try:transition(pure,req('cancelpartial',5000,[unused('joint','write'),unused('new','new-read')]),t[0]);v='BAD'
  except ValueError:v='UNKNOWN'
  check('unused_partial_cancel',v)
  r4=req('unused',5000,[unused('joint','write'),unused('new','new-read')]);q4=srev(r4);out=sac(q4)
  match('unused_all_remainder',st(out)=='RECONCILED_REPORTED_ONLY' and not held(ss()) and port(ss())['bundles']['joint']['status']=='RECONCILED',out)
  check('unused_replay',st(sac(q4)));check('no_reactivation',st(pr('again',[entry('reuse')])))
  match('old_report_remains',ss()['records']['a']['versions'][0]['observations'][0]['values']['minor']==35000)
  # A clean refresh updates only current declared account snapshots, retains caps.
  r5=req('roll',5000,[]);g2=SettlementHistory(h,Journal(path),owns_session=owns);q5=srev(r5);q6=srev({**r5,'id':'roll2'},g2)
  with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(lambda v:st(sac(v[0],gg=v[1])),[(q5,g),(q6,g2)]))
  match('stale_review_race',sorted(results)==['RECONCILED_REPORTED_ONLY','UNKNOWN'],results)
  match('fresh_roll_forward',registry(port(ss()))['epoch']['basis']=='basis1' and cap_result(registry(port(ss())))['cash_spent']==95000)
  # Account-level equality, never aggregate netting.
  two=deepcopy(ss());p2=port(two);p2['basis']['accounts']['second']=dict(opening=1000,reserve=0,basis='sec',currency='CNY')
  r=req('net',0,[],accounts={'wallet':dict(opening=6000,reserve=0,basis='w-new',currency='CNY'),'second':dict(opening=0,reserve=0,basis='s-new',currency='CNY')})
  try:transition(two,r,t[0]);v='BAD'
  except ValueError:v='UNKNOWN'
  check('second_account_no_netting',v)
  match('prior_source_history_no_mutation',port(ss())['basis_history'][0]==b and ss()['records']['a']['versions'][0]['forecast']==frozen['a'])
  q=srev(req('revoked',5000,[]));j.revoke(owner,tok,True);check('revoke_review',st(sac(q)))
 result=dict(classification='PUBLIC_AUTHORED_DEVELOPMENT_ONLY',count=len(rows),matches=sum(r['pass_'] for r in rows),rows=rows)
 (ROOT/'integration_results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2));print(json.dumps({k:v for k,v in result.items() if k!='rows'}|{'failures':[r for r in rows if not r['pass_']]},ensure_ascii=False,indent=2))
 assert set(exp)=={r['id'] for r in rows},(set(exp)-{r['id'] for r in rows})
 assert result['count']==result['matches']
if __name__=='__main__':main()
