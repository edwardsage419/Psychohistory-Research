from portfolio import *
from probe13 import host,start,turn,B,Q
from native_replay import binding
from tempfile import TemporaryDirectory
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
ROOT=Path(__file__).parent
NOW=datetime(2026,12,23,1,tzinfo=timezone.utc) # local 09:00
def ts(hour,minute=0):return f'2026-12-23T{hour:02d}:{minute:02d}+08:00'
def basis(n=70000,id='basis1',opening_source='source1',occupied=None,reserve=0,holds=None,asof=ts(9),through=ts(15),receipts=None,cashcap=None,timecap=300):
 return dict(id=id,scope=SCOPE,cash_cap=n if cashcap is None else cashcap,time_cap=timecap,cap_scope=CAP_SCOPE,as_of=asof,through=through,step=15,currency='CNY',calendar='cal',accounts={'wallet':dict(opening=n,reserve=reserve,basis=opening_source,currency='CNY')},available=[[ts(10),ts(15)]] if through==ts(15) else [[ts(10),through]],occupied=occupied or [],holds=holds or [],due=[],receipts=receipts or [],transfers=[])
def main():
 exp=json.loads((ROOT/'contract_cases.json').read_text())['cases'];rows=[]
 def check(k,actual,detail=None):rows.append(dict(id=k,expected=exp[k],actual=actual,pass_=actual==exp[k],detail=detail))
 def st(z):return z['status']
 with TemporaryDirectory() as d:
  t=[NOW];h=host(d,t);path=Path(d)/'journal.sqlite';j=Journal(path);owner='synthetic';token=j.grant(owner,True);other=j.grant('other',True);owners={}
  def owns(w,b):return owners.get((b['session_id'],b['session_instance']))==w
  g=PortfolioHistory(h,j,owns_session=owns)
  def new(text=B+Q,w=owner):
   v=start(h,text);b=binding(v);owners[(b['session_id'],b['session_instance'])]=w;return v
  def save(r,choice='甲',text=B+Q):
   v=new(text);z=g.select_review(owner,token,r,0,binding(v),choice,SAVE)
   assert st(z)=='REVIEW_REQUIRED',z
   a=g.select_accept(owner,token,z['challenge'],z['digest'],SAVE);assert st(a)=='SAVED_FORECAST_ONLY',a
   return v
  def entry(r,task='阅读',canonical='read',events=None,rev=1):return dict(record=r,revision=rev,tasks={task:canonical},accounts={'A':'wallet'},events=events or {},scope=NEW_SCOPE)
  a=save('a');b=save('b','乙');c=save('c');d1=save('different',text=B.replace('阅读要400','阅读要350')+Q)
  e=entry('a');f=entry('b','写作','write');shared=entry('c','阅读','read')
  def br(basis,prior,gg=None):return (gg or g).basis_review(owner,token,basis,prior)
  def ba(z,action=BASIS,digest=None,gg=None):return (gg or g).basis_accept(owner,token,z['challenge'],digest or z['digest'],action)
  def pr(bundle,entries,gg=None,replace=None):return (gg or g).portfolio_review(owner,token,bundle,entries,replace)
  def pa(z,act=RESERVE,gg=None):
   return (gg or g).portfolio_accept(owner,token,z['challenge'],z['digest'],act) if 'challenge' in z else z
  def cr(bundle):return g.cancel_review(owner,token,bundle)
  def ca(z,act=CANCEL):return g.cancel_accept(owner,token,z['challenge'],z['digest'],act)
  def state():return j.view(owner,token)
  check('no_basis',st(pr('a',[e])))
  x=g.preflight(owner,token,[e,f]);check('preflight_partial','MATCH' if st(x)=='NEEDS_CLARIFICATION' and x['required_cash_by_account']=={'wallet':90000} and x['required_minutes']==300 and x['record_write'] is False else 'BAD')
  before=state();z=br(basis(),0);check('basis_review_no_write',st(z) if before==state() else 'WROTE')
  check('basis_wrong_action',st(ba(z,action='确认付款')))
  check('basis_wrong_digest',st(ba(z,digest='0'*64)))
  check('basis_save',st(ba(z)));check('basis_one_use',st(ba(z)))
  x=g.preflight(owner,token,[e,f]);check('preflight_fresh_basis_no_question','MATCH' if st(x)=='INFEASIBLE' and 'question' not in x and x['record_write'] is False else 'BAD')
  za=pr('a',[e]);zb=pr('b',[f]);check('individual_a',st(za));check('individual_b',st(zb))
  z=pr('joint',[e,f]);check('joint_overbudget',st(z),z.get('preview'))
  check('joint_cap_gap','MATCH' if z.get('preview',{}).get('caps',{}).get('cash_shortfall')==20000 else 'BAD')
  check('joint_shortlist','MATCH' if z.get('alternatives',{}).get('certified_maximal')==[['a'],['b']] else 'BAD',z.get('alternatives'))
  z=pr('shared',[e,shared]);check('same_identity_shared_once','MATCH' if st(z)=='REVIEW_REQUIRED' and len(z['review']['placements'])==1 else 'BAD',z.get('reason'))
  check('shared_definition_conflict',st(pr('different',[e,entry('different','阅读','read')])))
  check('bad_account_map',st(pr('wrong',[{**e,'accounts':{'A':'nonesuch'}}])))
  check('unknown_task_map',st(pr('wrong',[{**e,'tasks':{'假任务':'read'}}])))
  check('duplicate_record',st(pr('dupe',[e,e])))
  check('wrong_record_revision',st(pr('wrong',[{**e,'revision':2}])))
  bind=binding(a);owners[(bind['session_id'],bind['session_instance'])]='other'
  check('foreign_source_owner',st(pr('wrong',[e])))
  owners[(bind['session_id'],bind['session_instance'])]=owner
  x=pa(za);check('save_first',st(x),x.get('reason'))
  x=g.preflight(owner,token,[e,f]);check('preflight_held_requires_replan','MATCH' if st(x)=='RECONCILIATION_REQUIRED' and x['held_records']==['a'] else 'BAD')
  check('reserve_no_real_authority','MATCH' if x['authority']=='NONE' and x['execution'] is False and x['commitment'] is False and x['resource_ledger_write'] is False else 'BAD')
  check('stale_competing_review',st(pa(zb)))
  check('same_record_twice',st(pr('dup',[e])))
  check('cross_plan_active_conflict',st(pr('b',[f])))
  check('active_shared_requires_reconcile',st(pr('shared',[shared])))
  before_replace=state();x=pr('replace-drop',[shared],replace=['a']);check('replacement_cannot_drop_record',st(x))
  x=pr('replace-too-expensive',[e,f],replace=['a']);check('replacement_infeasible_keeps_old','MATCH' if st(x)=='INFEASIBLE' and state()==before_replace else 'BAD')
  x=pr('shared-replace',[e,shared],replace=['a']);check('replacement_review_shared_once','MATCH' if st(x)=='REVIEW_REQUIRED' and len(x['review']['placements'])==1 else 'BAD')
  check('replacement_wrong_action',st(pa(x)))
  old_state=state()
  with j.tx(True) as db:db.execute("CREATE TRIGGER fail_replace BEFORE INSERT ON events BEGIN SELECT RAISE(ABORT,'fault'); END")
  failed=pa(x,REPLACE_HOLDS);check('replacement_rollback_old_intact','MATCH' if st(failed)=='UNKNOWN' and state()==old_state else 'BAD')
  with j.tx(True) as db:db.execute('DROP TRIGGER fail_replace')
  check('replacement_atomic_commit',st(pa(x,REPLACE_HOLDS)))
  y=state()['state']['portfolio']['bundles'];check('replacement_only_one_active','MATCH' if y['a']['status']=='REPLACED' and y['shared-replace']['status']=='HELD' and len(held(state()['state']))==1 else 'BAD')
  check('replacement_one_use',st(pa(x,REPLACE_HOLDS)))
  frozen=deepcopy(state()['state']['records']['a']['versions'][0]['forecast'])
  # Even before original start, the active research commitment blocks replacing the forecast.
  check('active_forecast_revision_blocked',st(g.select_review(owner,token,'a',1,binding(a),'乙',REPLACE)))
  z=cr('shared-replace');check('bad_cancel_action',st(ca(z,'执行付款')));check('cancel_release',st(ca(z)));check('cancel_replay',st(ca(z)))
  check('canceled_history_retained','MATCH' if state()['state']['portfolio']['bundles']['shared-replace']['status']=='CANCELED' and state()['state']['records']['a']['versions'][0]['forecast']==frozen else 'BAD')
  check('recovered_second',st(pr('b',[f])))
  check('canonical_mapping_change',st(pr('newA',[entry('a','阅读','new-read')])))
  zz=br(basis(90000,'basis2','source2'),1);check('basis_rebase',st(ba(zz)))
  z=pr('joint',[e,f]);check('joint_after_rebase',st(z),z.get('reason'))
  x=pa(z);check('reserve_joint',st(x))
  check('persisted_on_restart','MATCH' if Journal(path).view(owner,token)==state() else 'BAD')
  # Rebase to a lower reported balance, do not lose held reservations.
  zz=br(basis(80000,'basis3','source3'),2);check('basis_lower_preserves_holds',st(ba(zz)))
  check('new_plan_overcommit',st(pr('next',[entry('different','阅读','read3')])))
  # Cancel joint then preview two feasible options; rebase invalidates old challenges.
  assert st(ca(cr('joint')))=='RESEARCH_RELEASED_ONLY'
  z=pr('third',[entry('different','阅读','read3')])
  assert st(z)=='REVIEW_REQUIRED',z
  zz=br(basis(90000,'basis4','source4'),3);assert st(ba(zz))=='BASIS_RECORDED_ONLY'
  check('basis_move_stale_review',st(pa(z)))
  check('future_basis',st(br(basis(90000,'future','source5',asof=ts(9,15)),4)))
  check('prior_version_wrong',st(br(basis(90000,'wrong','source5'),3)))
  check('basis_history_identity_reuse',st(br(basis(90000,'basis2','source5'),4)))
  t[0]+=timedelta(minutes=15)
  z=g.preflight(owner,token,[e]);check('stale_basis_preflight','MATCH' if st(z)=='NEEDS_CLARIFICATION' and z['required_minutes']==180 else 'BAD')
  zz=br(basis(90000,'fresh-minute','source5',asof=ts(9,15)),4);assert st(ba(zz))=='BASIS_RECORDED_ONLY'
  check('historical_source_replay_current_basis',st(pr('fresh',[e])))
  # Existing time holds conflict after basis update.
  zz=pr('hold-again',[e]);assert st(pa(zz))=='RESEARCH_RESERVED_ONLY'
  zz=br(basis(90000,'blocked','source6',occupied=[[ts(10),ts(11)]],asof=ts(9,15)),5);assert st(ba(zz))=='BASIS_RECORDED_ONLY'
  check('held_basis_window_conflict',st(pr('next',[f])))
  # Source now cannot be revised/reserved/canceled post start without reconciliation.
  t[0]=datetime(2026,12,23,3,tzinfo=timezone.utc)
  check('basis_elapsed_hold',st(br(basis(90000,'elapsed','source7',asof=ts(11),through=ts(15)),6)))
  check('cancel_after_start',st(cr('hold-again')))
  zz=g.feedback_review(owner,token,'a',1,0,'add','synthetic-observation',dict(minor=41000,minutes=60,score=None,score_metric=None),t[0].isoformat(),'fictional report')
  assert st(zz)=='REVIEW_REQUIRED',zz
  x=g.feedback_accept(owner,token,zz['challenge'],zz['digest'],REPORT)
  check('feedback_does_not_release','MATCH' if st(x)=='SAVED_REPORTED_FEEDBACK_ONLY' and len(held(state()['state']))==1 else 'BAD')
  check('historical_forecast_unchanged','MATCH' if state()['state']['records']['a']['versions'][0]['forecast']==frozen else 'BAD')
  check('no_native_record_write','MATCH' if not (Path(d)/'native').exists() else 'BAD')
 # Separate controlled fresh owner and basis for source edges and concurrency.
 with TemporaryDirectory() as d:
  t=[NOW];h=host(d,t);path=Path(d)/'journal.sqlite';j=Journal(path);token=j.grant(owner,True);owners={}
  g=PortfolioHistory(h,j,owns_session=owns)
  aa=save('a');bb=save('b','乙');cc=save('c')
  # Reconstruct original source constraints rather than relying on a matching trial total.
  hold=save('hold',text=B+'，A账户另有未反映预留50人民币'+Q)
  reserve=save('floor',text=B.replace('保留0人民币','保留250人民币')+Q)
  occupied=save('occupied','乙',B.replace('今天10点到15点有空','今天10点到15点有空，今天12点到13点已占用')+Q)
  w1=save('w1','甲',B.replace('今天10点到15点','今天10点到13点')+Q)
  w2=save('w2','乙',B.replace('今天10点到15点','今天13点到15点')+Q)
  ev=next(iter(g.options._snapshot(binding(hold))['frame']['rows'][1]['problem']['holds']))['id']
  he=entry('hold','阅读','held-read',events={ev:'external-hold'})
  assert st(ba(br(basis(70000),0)))=='BASIS_RECORDED_ONLY'
  check('scope_missing',st(pr('x',[{**e,'scope':'unconfirmed'}])))
  zz=pr('source-stale',[e]);aa2=turn(h,aa,'阅读费用改成350人民币')
  check('source_modified',st(pa(zz)))
  check('source_hold_missing',st(pr('h',[he])))
  check('source_reserve_missing',st(pr('floor',[entry('floor','阅读','floor-task')])))
  check('source_occupied_missing',st(pr('occ',[entry('occupied','写作','occ-task')])))
  # A conditional receipt cannot increase actual basis; no actual action token.
  pending=[dict(id='pending',account='wallet',minor=100000,at=ts(10),kind='PENDING_EXTERNAL_RECEIPT')]
  assert st(ba(br(basis(30000,'pending-basis','source2',receipts=pending),1)))=='BASIS_RECORDED_ONLY'
  check('conditional_receipt_not_spendable',st(pr('c',[entry('c','阅读','c-task')])))
  # Basis exact mandatory hold mapping; a matching amount alone is insufficient.
  external=[dict(id='external-hold',account='wallet',minor=4000,scope='UNREFLECTED_EXISTING_HOLD')]
  assert st(ba(br(basis(90000,'holdwrong','source3',holds=external),2)))=='BASIS_RECORDED_ONLY'
  check('source_hold_wrong_amount',st(pr('h',[he])))
  # Existing reported mandatory events cannot disappear or change without reconciliation.
  check('old_basis_obligation_withdrawal',st(br(basis(90000,'remove-hold','source4'),3)))
  # New isolated owner/database for matched external hold (cannot overwrite prior report).
 with TemporaryDirectory() as d:
  t=[NOW];h=host(d,t);path=Path(d)/'journal.sqlite';j=Journal(path);token=j.grant(owner,True);owners={};g=PortfolioHistory(h,j,owns_session=owns)
  hh=save('hold',text=B+'，A账户另有未反映预留50人民币'+Q)
  oo=save('occupied','乙',B.replace('今天10点到15点有空','今天10点到15点有空，今天12点到13点已占用')+Q)
  ev=next(iter(g.options._snapshot(binding(hh))['frame']['rows'][1]['problem']['holds']))['id']
  he=entry('hold','阅读','held-read',events={ev:'external-hold'})
  external=[dict(id='external-hold',account='wallet',minor=5000,scope='UNREFLECTED_EXISTING_HOLD')]
  assert st(ba(br(basis(90000,holds=external,occupied=[[ts(12),ts(13)]]),0)))=='BASIS_RECORDED_ONLY'
  # Hold-source task 3h impossible with occupation, so use an exact alternative record.
  # Test exact event mapping with 2h selected plan and source occupied already in basis.
  hh2=save('hold2','乙',B+'，A账户另有未反映预留50人民币'+Q)
  ev=next(iter(g.options._snapshot(binding(hh2))['frame']['rows'][1]['problem']['holds']))['id']
  check('source_hold_exact',st(pr('h',[entry('hold2','写作','h-task',events={ev:'external-hold'})])))
  check('source_occupied_present',st(pr('occ',[entry('occupied','写作','occ-task')])))
 with TemporaryDirectory() as d:
  t=[NOW];h=host(d,t);path=Path(d)/'journal.sqlite';j=Journal(path);token=j.grant(owner,True);owners={};g=PortfolioHistory(h,j,owns_session=owns)
  # Different source windows can be disjoint; a common intersection would wrongly reject both.
  w1=save('w1','甲',B.replace('今天10点到15点','今天10点到13点')+Q)
  w2=save('w2','乙',B.replace('今天10点到15点','今天13点到15点')+Q)
  check('missing_global_cap',st(br({k:v for k,v in basis(90000).items() if k!='cash_cap'},0)))
  assert st(ba(br(basis(90000,cashcap=80000,timecap=240),0)))=='BASIS_RECORDED_ONLY'
  zz=pr('cap-conflict',[entry('w1','阅读','read'),entry('w2','写作','write')])
  check('balance_richer_than_budget','MATCH' if st(zz)=='INFEASIBLE' and zz['preview']['caps']['cash_shortfall']==10000 and zz['preview']['caps']['time_shortfall']==60 else 'BAD')
  assert st(ba(br(basis(90000,'newcap','source2'),1)))=='BASIS_RECORDED_ONLY'
  z=pr('windows' ,[entry('w1','阅读','read'),entry('w2','写作','write')])
  check('source_time_windows_joint','MATCH' if st(z)=='REVIEW_REQUIRED' and [(x['task'],x['start']) for x in z['review']['placements']]==[('read','2026-12-23T02:00+00:00'),('write','2026-12-23T05:00+00:00')] else 'BAD',z.get('reason'))
  # Two separate gateways use the same authoritative journal generation.
  g2=PortfolioHistory(h,Journal(path),owns_session=owns)
  z1=pr('win1',[entry('w1','阅读','read')]);z2=pr('win2',[entry('w2','写作','write')],g2)
  with ThreadPoolExecutor(max_workers=2) as pool:out=list(pool.map(lambda p:st(pa(p[0],gg=p[1])),[(z1,g),(z2,g2)]))
  check('cross_gateway_race','ONE' if sorted(out)==['RESEARCH_RESERVED_ONLY','UNKNOWN'] else 'BAD',out)
  state0=state();winner=next(k for k,v in state0['state']['portfolio']['bundles'].items() if v['status']=='HELD')
  loser='w2' if winner=='win1' else 'w1';le=entry(loser,'写作' if loser=='w2' else '阅读','write' if loser=='w2' else 'read')
  z=pr('retry',[le]);assert st(z)=='REVIEW_REQUIRED',z
  with j.tx(True) as db:db.execute("CREATE TRIGGER fail_event BEFORE INSERT ON events BEGIN SELECT RAISE(ABORT,'fault'); END")
  failed=pa(z);check('db_rollback','MATCH' if st(failed)=='UNKNOWN' and state()==state0 else 'BAD')
  with j.tx(True) as db:db.execute('DROP TRIGGER fail_event')
  assert st(pa(z))=='RESEARCH_RESERVED_ONLY'
  check('duplicate_bundle',st(pr('retry',[le])))
  z=cr(winner);j.revoke(owner,token,True)
  check('pending_review_revoked',st(ca(z)))
 result=dict(classification='PUBLIC_AUTHORED_DEVELOPMENT_ONLY',count=len(rows),matches=sum(x['pass_'] for x in rows),rows=rows)
 assert set(exp)=={x['id'] for x in rows},(set(exp)-{x['id'] for x in rows})
 (ROOT/'integration_results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2));print(json.dumps({**{k:v for k,v in result.items() if k!='rows'},'failures':[x for x in rows if not x['pass_']]},ensure_ascii=False,indent=2))
if __name__=='__main__':main()
