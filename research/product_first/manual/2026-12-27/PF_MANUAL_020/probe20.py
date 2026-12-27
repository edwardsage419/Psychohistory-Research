from monthly import *
from probe19 import account,basis,request,pay,refund,labor,rem,update,ext,READ,WRITE
from probe13 import host,start,turn,B,Q
from native_replay import binding
from tempfile import TemporaryDirectory
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def st(x):return x['status']
def ts(day,h=0,m=0,month=1):return f'2027-{month:02d}-{day:02d}T{h:02d}:{m:02d}:00+08:00'
def feb(day,h=0,m=0):return ts(day,h,m,2)
def budget(id='2027-01',cash=90000,time=12000,start=ts(1),end=feb(1),offset=480):
 return dict(id=id,scope=MONTH_SCOPE,start=start,end=end,offset_minutes=offset,cash_cap=cash,time_cap=time)
def win(id,a,z,ac,avail=(),holds=(),due=(),receipts=(),transfers=(),occupied=()):
 x=basis(id,a,z,ac,0,0,list(avail),holds,due,receipts,transfers,occupied)
 return {k:v for k,v in x.items() if k not in ('cash_cap','time_cap')}
def ctask(k,m,t,a=None,z=None,scope=LONG_SCOPE):
 return dict(task=k,scope=CARRY_SCOPE,account='wallet',minor=m,minutes=t,window=None if a is None else dict(release=a,deadline=z,scope=scope,evidence='fiction-revisable'))
HOLD=dict(id='ext:hold',account='wallet',minor=10000,scope='UNREFLECTED_EXISTING_HOLD')
DUE=dict(id='ext:bill',account='wallet',minor=20000,at=ts(2,11),scope='UNHELD_MANDATORY_DEBIT')
PENDING=dict(id='pending:income',account='wallet',minor=20000,at=ts(4,10),kind='PENDING_EXTERNAL_RECEIPT')
OCC=[ts(2,10),ts(2,10,30)]
def setup(d,*,link=False,cash=90000,time=12000):
 t=[clock(ts(1))];h=host(d,t);path=Path(d)/'journal.sqlite';j=Journal(path);o='fixture';tok=j.grant(o,True);other=j.grant('other',True);owners={}
 owns=lambda w,b:owners.get((b['session_id'],b['session_instance']))==w;mono=[0.];g=MonthlyHistory(h,j,owns_session=owns,mono=lambda:mono[0])
 def state():return j.view(o,tok)
 def ss():return state()['state']
 def act(q,method,action,gg=None,who=o,token=tok,digest=None):
  if 'challenge' not in q:return q
  return getattr(gg or g,method)(who,token,q['challenge'],digest or q['digest'],action)
 def mr(kind,r):return g.month_review(o,tok,kind,r)
 def ma(q,kind='shift20',**kw):return act(q,'month_accept',dict(open20=MONTH_OPEN,shift20=WINDOW_SHIFT,close20=MONTH_CLOSE)[kind],**kw)
 def adv(r):return act(g.advance_review(o,tok,r),'advance_accept',ADVANCE)
 def save(r,choice='甲',text=B+Q):
  v=start(h,text);b=binding(v);owners[b['session_id'],b['session_instance']]=o
  q=g.select_review(o,tok,r,0,b,choice,SAVE);assert st(q)=='REVIEW_REQUIRED',q
  a=act(q,'select_accept',SAVE);assert st(a)=='SAVED_FORECAST_ONLY',a
  return v
 def ent(r,l='阅读',c='read'):return dict(record=r,revision=1,tasks={l:c},accounts={'A':'wallet'},events={},scope=NEW_SCOPE)
 def reserve(bid,es):
  q=g.portfolio_review(o,tok,bid,es);assert st(q)=='REVIEW_REQUIRED',q
  a=act(q,'portfolio_accept',RESERVE);assert st(a)=='RESEARCH_RESERVED_ONLY',a
 def rp(id,move,links=()):return g.replan_review(o,tok,dict(id=id,scope=FLEX,movable=list(move),links=list(links),source=None))
 def report(text,id,ac,payment=None,work=None,refund=None,remaining=None):
  draft=g.draft_report(o,tok,text);assert st(draft)=='DRAFT_ONLY',draft
  c=dict(id=id,generation=draft['journal_generation'],basis_hash=draft['basis_hash'],source_hash=draft['source_hash'],scope=CONFIRM18,accounts=ac,payment=payment,work=work,refund=refund,remaining=remaining)
  return act(g.report_review(o,tok,text,c),'report_accept',REPORT18)
 b=budget(cash=cash,time=time);w=win('jan-window0',ts(1),ts(3,23),account(200000,10000,'jan-open'),[[ts(1,10),ts(1,15)],[ts(2,10),ts(2,15)]],[HOLD],[DUE],[PENDING],occupied=[OCC])
 q=mr('open20',dict(budget=b,window=w));assert st(q)=='REVIEW_REQUIRED',q
 a=ma(q,'open20');assert st(a)=='MONTH_OPENED_RESEARCH_ONLY',a
 t[0]=clock(ts(1,9));a=adv(request('jan-morning',1,ts(1,9),account(200000,10000,'jan-9')));assert st(a)=='SEGMENTS_RECONCILED_REPORTED_ONLY',a
 read=save('a');alias=save('alias')
 writing=B.replace('写作要500人民币和2小时','写作要500人民币和1小时').replace('今天10点到15点','今天13点到15点')+Q
 save('b','乙',writing)
 reserve('reading',[ent('a'),ent('alias')]);reserve('writing',[ent('b','写作','write')])
 if link:
  q=rp('initial-link',[READ,WRITE],[[READ,WRITE]]);assert st(act(q,'replan_accept',REPLAN))=='RESEARCH_REPLANNED_ONLY',q
 t[0]=clock(ts(1,12,30));a=report('阅读，本次已付350元，本次已工作150分钟，剩余费用不超过50元，剩余工时不超过60分钟，尚未完成','read-first',account(165000,10000,'read-first'),dict(receipt='bank:read-first',at=ts(1,10)),dict(segment='work:read-first',start=ts(1,10),end=ts(1,12,30)),remaining=dict(schedule='UNSCHEDULED',start=None,end=None))
 assert st(a)=='REPORTED_SEGMENTS_RECONCILED_ONLY',a
 return locals()
def first_shift(x,readwindow=True):
 ac=account(165000,10000,'shift1');r=request('shift-cut1',len(port(x['ss']())['basis_history']),ts(1,12,45),ac)
 w=win('jan-window1',ts(1,12,45),ts(4,12,45),ac,[[ts(1,12,45),ts(1,15)],[ts(2,10),ts(2,15)],[ts(3,9),ts(3,12)]],[HOLD],[DUE],[PENDING],occupied=[OCC])
 return dict(scope=SHIFT_SCOPE,closing=r,external=[],next_window=w,carry=[ctask(READ,5000,60,ts(10,9),ts(20,15)) if readwindow else ctask(READ,5000,60),ctask(WRITE,50000,60)])
def simple_shift(x,id,cut,through,cash,avail,carry=(),external=(),receipts=(),due=(),occupied=()):
 ac=account(cash,10000,id);p=port(x['ss']())
 return dict(scope=SHIFT_SCOPE,closing=request(id+'-cut',len(p['basis_history']),cut,ac),external=list(external),next_window=win(id,cut,through,ac,avail,[HOLD],due,receipts,occupied=occupied),carry=list(carry))
def main():
 exp=json.loads((ROOT/'contract_cases.json').read_text())['cases'];rows=[]
 def ck(k,v,detail=None):rows.append(dict(id=k,expected=exp[k],actual=v,pass_=exp[k]==v,detail=detail))
 def mt(k,v,detail=None):ck(k,'MATCH' if v else 'BAD',detail)
 with TemporaryDirectory() as d:
  x=setup(d);g=x['g'];o=x['o'];tok=x['tok'];t=x['t'];ss=x['ss'];state=x['state'];mr=x['mr'];ma=x['ma'];act=x['act']
  p=port(ss());anchor=deepcopy(p['current_budget20']);forecasts={k:deepcopy(v['versions'][0]['forecast']) for k,v in ss()['records'].items()}
  mt('full_month_cap_above_legacy_limit',anchor['anchor']['budget']['time_cap']==12000 and p['basis']['time_cap']==10080 and remaining20(ss())['caps']['time_remaining']==11850)
  mt('monthly_partial_before_shift',remaining20(ss())['caps']==dict(cash_spent=35000,time_spent=150,cash_remaining=55000,time_remaining=11850))
  t[0]=clock(ts(1,12,45));r=first_shift(x);before=state()
  q=g.window_draft(o,tok);mt('window_readonly_card',st(q)=='DRAFT_ONLY' and q['resources']['budget']['id']=='2027-01' and state()==before)
  ck('legacy_rollover_denied',st(g.rollover_review(o,tok,{})))
  bad=deepcopy(r);bad['scope']='unknown';ck('shift_explicit_scope',st(mr('shift20',bad)))
  bad=deepcopy(r);bad['next_window']['cash_cap']=90000;ck('shift_cap_input_rejected',st(mr('shift20',bad)))
  bad=deepcopy(r);bad['next_window']['time_cap']=12000;ck('shift_time_reset_rejected',st(mr('shift20',bad)))
  bad=deepcopy(r);bad['next_window']['as_of']=ts(1,13);ck('horizon_gap_rejected',st(mr('shift20',bad)))
  bad=deepcopy(r);bad['next_window']['through']=ts(5,12,45);ck('grid_limit_preserved',st(mr('shift20',bad)))
  bad=deepcopy(r);bad['next_window']['occupied']=[];ck('fixed_calendar_preserved',st(mr('shift20',bad)))
  bad=deepcopy(r);bad['next_window']['holds']=[];ck('external_hold_preserved',st(mr('shift20',bad)))
  bad=deepcopy(r);bad['next_window']['due']=[];ck('future_due_preserved',st(mr('shift20',bad)))
  bad=deepcopy(r);bad['next_window']['receipts']=[];ck('future_receipt_preserved',st(mr('shift20',bad)))
  bad=deepcopy(r);bad['carry'][0]['minor']=0;ck('carried_amount_unchanged',st(mr('shift20',bad)))
  bad=deepcopy(r);bad['carry'].pop();ck('exact_carry_coverage',st(mr('shift20',bad)))
  bad=deepcopy(r);bad['carry'][0]['window']['scope']=EXTEND_SCOPE;ck('long_window_explicit_authority',st(mr('shift20',bad)))
  bad=deepcopy(r);bad['carry'][0]['window']['release']=ts(10,9,5);ck('long_window_grid',st(mr('shift20',bad)))
  bad=deepcopy(r);bad['closing']['accounts']['wallet']['opening']+=20000;bad['next_window']['accounts']=bad['closing']['accounts'];ck('no_unreceived_income_credit',st(mr('shift20',bad)))
  bad=deepcopy(r);bad['next_window']['id']='jan-window0';ck('basis_identity_reuse',st(mr('shift20',bad)))
  bad=deepcopy(r);bad['scope']=MONTH_CLOSE_SCOPE;bad['next_budget']=budget('2027-02',60000,4800,feb(1),ts(1,month=3));ck('premature_month_close',st(mr('close20',bad)))
  mt('rejected_shift_attempts_no_write',before==state())
  q=mr('shift20',r);mt('shift_preview_no_write',st(q)=='REVIEW_REQUIRED' and before==state(),q)
  assert st(q)=='REVIEW_REQUIRED',q
  v=q['review']['resources'];mt('future_parked_no_fake_slot',v['status']=='CONSISTENT_WITH_FUTURE_COMMITMENTS' and v['future_commitments'][0]['task']==READ and v['future_commitments'][0]['minor']==5000 and next(z for z in v['held'] if z['task']=='read')['start'] is None,v)
  mt('existing_appointment_kept',next(z for z in v['held'] if z['task']=='write')['start']==utcstamp(clock(ts(1,13))))
  mt('monthly_caps_not_reset',v['caps']==dict(cash_spent=35000,time_spent=150,cash_remaining=55000,time_remaining=11850) and v['reserved']==dict(cash=55000,time=120) and not v['whole_month_schedule_proven'],v)
  ck('shift_wrong_action',st(act(q,'month_accept',MONTH_CLOSE)))
  ck('shift_wrong_digest',st(ma(q,digest='0'*64)));ck('shift_wrong_owner',st(ma(q,who='other',token=x['other'])))
  gg=MonthlyHistory(x['h'],Journal(x['path']),owns_session=x['owns'],mono=lambda:x['mono'][0])
  q2=gg.month_review(o,tok,'shift20',r);assert st(q2)=='REVIEW_REQUIRED'
  with x['j'].tx(True) as db:db.execute("CREATE TRIGGER fail_shift BEFORE INSERT ON events BEGIN SELECT RAISE(ABORT,'fault'); END")
  mt('shift_atomic_fault',st(ma(q))=='UNKNOWN' and before==state())
  with x['j'].tx(True) as db:db.execute('DROP TRIGGER fail_shift')
  a=ma(q);ck('shift_commit',st(a));assert st(a)=='WINDOW_SHIFTED_RESEARCH_ONLY',a
  ck('shift_replay',st(ma(q)));ck('shift_stale_independent_challenge',st(ma(q2,gg=gg)))
  p=port(ss());mt('month_anchor_unchanged',p['current_budget20']==anchor and not p.get('budget_closures20') and len(p['window_rolls20'])==1)
  mt('forecasts_unchanged',all(v['versions'][0]['forecast']==forecasts[k] for k,v in ss()['records'].items()))
  ck('parked_task_cancellation_blocked',st(g.cancel_review(o,tok,'reading')))
  ck('parked_task_not_movableduring_current',st(x['rp']('move-future',[READ])))
  # A free new task can fit today even while a later task has no date in this window.
  free=B.replace('培训要600人民币和4小时','培训要0人民币和15分钟').replace('今天10点到15点','今天14点45分到15点')+Q
  paid=free.replace('培训要0人民币','培训要100人民币')
  x['save']('free','丙',free);x['save']('paid','丙',paid)
  q=g.portfolio_review(o,tok,'costly',[x['ent']('paid','培训','paid')]);ck('future_reserve_prevents_paid_new_plan',st(q),q)
  q=g.portfolio_review(o,tok,'free-plan',[x['ent']('free','培训','free')]);mt('local_plan_with_future_hold',st(q)=='REVIEW_REQUIRED' and q['review']['caps']['cash_required']==55000 and q['review']['caps']['cash_cap']==55000,q)
  mt('local_preview_future_no_old_fake_slot',next(v for v in q['review']['existing'] if v['task']=='read')['start'] is None and q['review']['monthly_budget']['cash_cap']==90000)
  a=act(q,'portfolio_accept',RESERVE);ck('local_plan_commit',st(a))
  mt('future_hold_counted_once',remaining20(ss())['reserved']==dict(cash=55000,time=135))
  try:admission_names20(ss(),[dict(tasks={'read':'read'})]);v='BAD'
  except ValueError:v='UNKNOWN'
  ck('future_identity_cannot_reserve_twice',v)
  try:admission_names20(ss(),[dict(tasks={str(i):'extra-'+str(i) for i in range(6)})]);v='BAD'
  except ValueError:v='UNKNOWN'
  ck('admission_preserves_rollover_task_limit',v)

  t[0]=clock(ts(1,14));a=x['report']('写作，本次已付500元，本次已工作60分钟，已完成','write-done',account(115000,10000,'write-done'),dict(receipt='bank:write',at=ts(1,13,15)),dict(segment='work:write',start=ts(1,13),end=ts(1,14)))
  mt('next_activity_same_month_cap',st(a)=='REPORTED_SEGMENTS_RECONCILED_ONLY' and a['remaining']['caps']['cash_spent']==85000 and a['remaining']['caps']['cash_remaining']==5000,a)
  t[0]=clock(ts(1,15));a=x['report']('培训，本次已工作15分钟，已完成','free-done',account(115000,10000,'free-done'),work=dict(segment='work:free',start=ts(1,14,45),end=ts(1,15)))
  mt('free_local_actual',st(a)=='REPORTED_SEGMENTS_RECONCILED_ONLY' and a['remaining']['caps']['time_spent']==225,a)
  # Exact old horizon boundary; old external bills and deposits settle without adding task budget.
  t[0]=clock(ts(4,12,45));ex=[ext('PAY_DUE',ref=DUE['id'],receipt='bank:bill',account='wallet',minor=20000,at=ts(2,11)),ext('RECEIVE_PENDING',ref=PENDING['id'],receipt='bank:income',account='wallet',minor=20000,at=ts(4,10))]
  r2=simple_shift(x,'jan-window2',ts(4,12,45),ts(7,12,45),115000,[[ts(5,9),ts(5,12)]],[ctask(READ,5000,60)],ex)
  a=ma(mr('shift20',r2));mt('exact_horizon_roll_no_budget_reset',st(a)=='WINDOW_SHIFTED_RESEARCH_ONLY' and a['result']['resources']['caps']['cash_spent']==85000 and a['result']['resources']['caps']['cash_remaining']==5000 and a['result']['resources']['status']=='CONSISTENT_WITH_FUTURE_COMMITMENTS',a)
  mt('external_actual_does_not_change_task_cap',not port(ss())['basis']['due'] and not port(ss())['basis']['receipts'] and port(ss())['basis']['accounts']['wallet']['opening']==115000)
  t[0]=clock(ts(7,12,45));r3=simple_shift(x,'jan-window3',ts(7,12,45),ts(10,12,45),115000,[[ts(10,9),ts(10,12)]],[ctask(READ,5000,60)])
  a=ma(mr('shift20',r3));mt('future_becomes_due_when_window_reaches_release',st(a)=='WINDOW_SHIFTED_RESEARCH_ONLY' and a['result']['resources']['status']=='REPLAN_REQUIRED' and not a['result']['resources']['future_commitments'] and a['result']['resources']['unresolved_current']==[READ],a)
  q=x['rp']('read-january',[READ]);mt('long_task_replan_uses_new_actual_calendar',st(q)=='REVIEW_REQUIRED' and q['review']['placements'][0]['start']==utcstamp(clock(ts(10,9))) and q['review']['placements'][0]['end']==utcstamp(clock(ts(10,10))),q)
  ck('long_task_replan_commit',st(act(q,'replan_accept',REPLAN)))
  t[0]=clock(ts(10,10));a=x['report']('阅读，本次已付50元，本次已工作60分钟，已完成','read-last',account(110000,10000,'read-last'),dict(receipt='bank:read-last',at=ts(10,9,15)),dict(segment='work:read-last',start=ts(10,9),end=ts(10,10)))
  mt('lifetime_and_month_after_delayed_completion',st(a)=='REPORTED_SEGMENTS_RECONCILED_ONLY' and a['remaining']['caps']==dict(cash_spent=90000,time_spent=285,cash_remaining=0,time_remaining=11715) and a['remaining']['lifetime']==dict(cash=90000,minutes=285),a)
  # Repeated short windows span the full calendar month. No new month cap until February.
  steps=0;ok=True
  while clock(port(ss())['basis']['through'])<clock(feb(1)):
   old=port(ss())['basis'];cut=clock(old['through']);z=min(cut+timedelta(days=3),clock(feb(1)));t[0]=cut;steps+=1
   r0=simple_shift(x,'jan-later-'+str(steps),utcstamp(cut),utcstamp(z),110000,[],[])
   v=ma(mr('shift20',r0));ok &= st(v)=='WINDOW_SHIFTED_RESEARCH_ONLY' and v['result']['resources']['caps']['cash_remaining']==0 and v['result']['resources']['caps']['time_spent']==285 and port(ss())['current_budget20']==anchor
   if not ok:break
  mt('full_calendar_month_multiwindow_no_reset',ok and steps>=6 and clock(port(ss())['basis']['through'])==clock(feb(1)) and not port(ss()).get('budget_closures20'),dict(steps=steps))
  t[0]=clock(feb(1));ac=account(110000,10000,'feb-opening');r4=dict(scope=MONTH_CLOSE_SCOPE,closing=request('jan-close',len(port(ss())['basis_history']),feb(1),ac),external=[],next_window=win('feb-window0',feb(1),feb(4),ac,[[feb(1,10),feb(1,15)]],[HOLD]),carry=[],next_budget=budget('2027-02',60000,4800,feb(1),ts(1,month=3)))
  mt('month_close_card_mode',g.window_draft(o,tok)['mode']=='MONTH_CLOSE_DUE')
  q=mr('close20',r4);mt('month_close_preview',st(q)=='REVIEW_REQUIRED' and q['review']['closing_actual']['caps']['cash_spent']==90000 and q['review']['resources']['caps']['cash_remaining']==60000,q)
  a=ma(q,'close20');mt('only_month_boundary_resets_caps',st(a)=='MONTH_CLOSED_RESEARCH_ONLY' and a['result']['resources']['caps']==dict(cash_spent=0,time_spent=0,cash_remaining=60000,time_remaining=4800) and a['result']['resources']['lifetime']==dict(cash=90000,minutes=285),a)
  closed=deepcopy(port(ss())['budget_closures20'][0]);mt('jan_closure_retained_roll_chain',closed['body']['anchor']==anchor['anchor'] and len(port(ss())['window_rolls20'])==steps+3)
  t[0]=clock(feb(1,9));r5=request('feb-old-refund',len(port(ss())['basis_history']),feb(1,9),account(120000,10000,'feb-refund'),[refund(READ,10000,feb(1,8),'bank:old-refund','bank:read-first')])
  a=x['adv'](r5);mt('old_month_refund_balance_not_new_budget',st(a)=='SEGMENTS_RECONCILED_REPORTED_ONLY' and a['remaining']['caps']['cash_remaining']==60000 and a['remaining']['prior_payment_refunds']==10000 and a['remaining']['lifetime']['cash']==80000 and port(ss())['basis']['accounts']['wallet']['opening']==120000,a)
  mt('month_close_frozen_and_restart',port(ss())['budget_closures20'][0]==closed and Journal(x['path']).view(o,tok)==state())
  prog=g.progress(o,tok);mt('monthly_progress_preserves_forecast_and_actual_rows',st(prog)=='PROGRESS_ONLY' and prog['progress']['resources']['caps']['cash_remaining']==60000 and len(prog['progress']['tasks'])==3 and any(v['task']=='read' and v['forecast']['minor']==40000 and v['reported']['minor']==30000 for v in prog['progress']['tasks']),prog)
  bad=ss();bad['portfolio']['window_rolls20'][0]['body']['monthly_caps']['cash_spent']=0
  try:check20(port(bad));v='BAD'
  except ValueError:v='UNKNOWN'
  ck('window_roll_chain_tamper',v)
 # Future predecessor cannot legitimize a successor within today's schedule.
 with TemporaryDirectory() as d:
  x=setup(d,link=True);x['t'][0]=clock(ts(1,12,45));a=x['ma'](x['mr']('shift20',first_shift(x)))
  mt('future_predecessor_blocks_local_successor',st(a)=='WINDOW_SHIFTED_RESEARCH_ONLY' and a['result']['resources']['status']=='REPLAN_REQUIRED' and a['result']['resources']['unresolved_current']==[WRITE],a)
  ck('replan_cannot_ignore_future_predecessor',st(x['rp']('blocked',[WRITE])))
  # Missing flexible window retains old constraints and blocks new allocations.
 with TemporaryDirectory() as d:
  x=setup(d);x['t'][0]=clock(ts(1,12,45));a=x['ma'](x['mr']('shift20',first_shift(x,False)))
  mt('no_assumed_future_deadline',st(a)=='WINDOW_SHIFTED_RESEARCH_ONLY' and a['result']['resources']['status']=='REPLAN_REQUIRED' and not a['result']['resources']['future_commitments'],a)
 # A changed current calendar can invalidate a still-future placement; no automatic funds released.
 with TemporaryDirectory() as d:
  x=setup(d);x['t'][0]=clock(ts(1,12,45));r=first_shift(x);r['next_window']['occupied'].append([ts(1,13),ts(1,14)])
  a=x['ma'](x['mr']('shift20',r));mt('overlap_change_preserves_unresolved_hold',st(a)=='WINDOW_SHIFTED_RESEARCH_ONLY' and a['result']['resources']['status']=='REPLAN_REQUIRED' and a['result']['resources']['reserved']['cash']==55000,a)
 # Independently verify the future commitment reserve in account balance and time, not just monthly cash cap.
 with TemporaryDirectory() as d:
  x=setup(d,cash=200000);x['t'][0]=clock(ts(1,12,45));a=x['ma'](x['mr']('shift20',first_shift(x)));assert st(a)=='WINDOW_SHIFTED_RESEARCH_ONLY'
  costly=B.replace('本周我有700人民币','本周我有2000人民币').replace('A账户余额700人民币','A账户余额2000人民币').replace('培训要600人民币和4小时','培训要825人民币和15分钟').replace('今天10点到15点','今天14点45分到15点')+Q
  x['save']('bank-cost','丙',costly)
  q=x['g'].portfolio_review(x['o'],x['tok'],'bank-cost',[x['ent']('bank-cost','培训','bank-cost')]);ck('future_reserve_blocks_account_cash_even_with_budget',st(q),q)
 with TemporaryDirectory() as d:
  x=setup(d,time=300);x['t'][0]=clock(ts(1,12,45));a=x['ma'](x['mr']('shift20',first_shift(x)));assert st(a)=='WINDOW_SHIFTED_RESEARCH_ONLY'
  long=B.replace('培训要600人民币和4小时','培训要0人民币和45分钟').replace('今天10点到15点','今天14点到15点')+Q
  x['save']('time-cost','丙',long)
  q=x['g'].portfolio_review(x['o'],x['tok'],'time-cost',[x['ent']('time-cost','培训','time-cost')]);ck('future_reserve_blocks_monthly_time',st(q),q)
 # A future task with an explicitly too-short deadline cannot be "safe parked".
 with TemporaryDirectory() as d:
  x=setup(d);x['t'][0]=clock(ts(1,12,45));r=first_shift(x);r['carry'][0]['window']['deadline']=ts(10,9,15)
  a=x['ma'](x['mr']('shift20',r));mt('future_hard_window_conflict_not_parked',st(a)=='WINDOW_SHIFTED_RESEARCH_ONLY' and a['result']['resources']['status']=='REPLAN_REQUIRED' and not a['result']['resources']['future_commitments'] and any(v['reason']=='earliest_finish_after_deadline' for v in a['result']['resources']['temporal_bound_conflicts']),a)
 # Retain the same partially paid task beyond the actual January/February boundary.
 with TemporaryDirectory() as d:
  x=setup(d);x['t'][0]=clock(ts(1,12,45));r=first_shift(x);r['carry'][0]['window'].update(release=feb(10,9),deadline=feb(15,15))
  a=x['ma'](x['mr']('shift20',r));assert st(a)=='WINDOW_SHIFTED_RESEARCH_ONLY'
  x['t'][0]=clock(ts(1,14));a=x['report']('写作，本次已付500元，本次已工作60分钟，已完成','write-done',account(115000,10000,'write-done'),dict(receipt='bank:write',at=ts(1,13,15)),dict(segment='work:write',start=ts(1,13),end=ts(1,14)));assert st(a)=='REPORTED_SEGMENTS_RECONCILED_ONLY'
  x['t'][0]=clock(ts(4,12,45));ex=[ext('PAY_DUE',ref=DUE['id'],receipt='bank:bill',account='wallet',minor=20000,at=ts(2,11)),ext('RECEIVE_PENDING',ref=PENDING['id'],receipt='bank:income',account='wallet',minor=20000,at=ts(4,10))]
  a=x['ma'](x['mr']('shift20',simple_shift(x,'febcarry-2',ts(4,12,45),ts(7,12,45),115000,[],[ctask(READ,5000,60)],ex)));assert st(a)=='WINDOW_SHIFTED_RESEARCH_ONLY'
  i=0
  while clock(port(x['ss']())['basis']['through'])<clock(feb(1)):
   cut=clock(port(x['ss']())['basis']['through']);z=min(cut+timedelta(days=3),clock(feb(1)));x['t'][0]=cut;i+=1
   a=x['ma'](x['mr']('shift20',simple_shift(x,'febcarry-'+str(i+2),utcstamp(cut),utcstamp(z),115000,[],[ctask(READ,5000,60)])));assert st(a)=='WINDOW_SHIFTED_RESEARCH_ONLY',a
  x['t'][0]=clock(feb(1));ac=account(115000,10000,'feb-carry-open');r=dict(scope=MONTH_CLOSE_SCOPE,closing=request('jan-carry-close',len(port(x['ss']())['basis_history']),feb(1),ac),external=[],next_window=win('feb-carry-window',feb(1),feb(4),ac,[],[HOLD]),carry=[ctask(READ,5000,60)],next_budget=budget('2027-02',10000,180,feb(1),ts(1,month=3)))
  # A low new budget may be confirmed as real, but cannot erase an outstanding claim.
  low=deepcopy(r);low['next_budget']['cash_cap']=3000
  f,out=shift20(x['ss'](),low,x['t'][0],x['g'].snapshots(x['ss'](),x['o']),month_close=True)
  mt('low_next_month_cap_preserves_future_commitment',out['resources']['status']=='OVERCOMMITTED' and out['resources']['gaps']['cash']==2000 and out['resources']['reserved']['cash']==5000,out['resources'])
  q=x['mr']('close20',r);a=x['ma'](q,'close20')
  mt('future_task_carried_into_following_month',st(a)=='MONTH_CLOSED_RESEARCH_ONLY' and a['result']['closing_actual']['caps']['cash_spent']==85000 and a['result']['resources']['caps']['cash_spent']==0 and a['result']['resources']['future_commitments'][0]['task']==READ and a['result']['resources']['uncommitted_cap']['cash']==5000 and a['result']['resources']['lifetime']['cash']==85000,a)
  p=port(x['ss']());mt('long_window_version_and_identity_persist',len(p['period_windows'][uid(*READ)])==1 and set(active(x['ss']()))=={uid(*READ)} and p['bundles']['reading']['original_placements'][0]['minor']==40000)
  # The new horizon reaches the same authorized February release, no implicit new time revision.
  x['t'][0]=clock(feb(4));a=x['ma'](x['mr']('shift20',simple_shift(x,'feb-carry-2',feb(4),feb(7),115000,[],[ctask(READ,5000,60)])));assert st(a)=='WINDOW_SHIFTED_RESEARCH_ONLY'
  x['t'][0]=clock(feb(7));a=x['ma'](x['mr']('shift20',simple_shift(x,'feb-carry-3',feb(7),feb(10,12),115000,[[feb(10,9),feb(10,12)]],[ctask(READ,5000,60)])));assert st(a)=='WINDOW_SHIFTED_RESEARCH_ONLY'
  q=x['rp']('feb-read',[READ]);mt('cross_month_release_enters_real_window',st(q)=='REVIEW_REQUIRED' and q['review']['placements'][0]['start']==utcstamp(clock(feb(10,9))) and q['review']['caps']['cash_remaining']==10000,q)
 # Confirmed future release may cross real month boundary; cap does not make future availability known.
 with TemporaryDirectory() as d:
  t=[clock(ts(1))]
  h=host(d,t);j=Journal(Path(d)/'empty.sqlite');o='fixture';tok=j.grant(o,True);g=MonthlyHistory(h,j,owns_session=lambda *_:False)
  ac=account(100000,10000,'empty');w=win('open-only',ts(1),ts(3),ac)
  for bad in (budget(start=ts(2)),budget(end=feb(2)),budget(offset=0),budget(time=50000)):
   ck('invalid_month_'+str(('start' if bad['start']!=ts(1) else 'end' if bad['end']!=feb(1) else 'offset' if bad['offset_minutes']!=480 else 'cap')),st(g.month_review(o,tok,'open20',dict(budget=bad,window=w))))
  q=g.month_review(o,tok,'open20',dict(budget=budget(),window=w));assert st(q)=='REVIEW_REQUIRED',q
  ck('open_wrong_action',st(g.month_accept(o,tok,q['challenge'],q['digest'],WINDOW_SHIFT)))
  a=g.month_accept(o,tok,q['challenge'],q['digest'],MONTH_OPEN);ck('valid_empty_month_open',st(a))
  ck('second_month_open_denied',st(g.month_review(o,tok,'open20',dict(budget=budget(),window=w))))
  ck('legacy_basis_reset_denied',st(g.basis_review(o,tok,new_basis(w,budget_nominal(budget())),1)))
  t[0]=clock(ts(3,0,15));ac2=account(100000,10000,'gap');r=dict(scope=SHIFT_SCOPE,closing=request('gap-cut',1,ts(3,0,15),ac2),external=[],next_window=win('gap',ts(3,0,15),ts(5),ac2),carry=[])
  ck('cannot_skip_unobserved_calendar_gap',st(g.month_review(o,tok,'shift20',r)))
 # Expiry and explicit revocation protect shift.
 with TemporaryDirectory() as d:
  x=setup(d);x['t'][0]=clock(ts(1,12,45));q=x['mr']('shift20',first_shift(x));assert st(q)=='REVIEW_REQUIRED';x['mono'][0]=100000
  ck('shift_expired',st(x['ma'](q)));q=x['mr']('shift20',first_shift(x));assert st(q)=='REVIEW_REQUIRED';x['j'].revoke(x['o'],x['tok'],True);ck('shift_revoked',st(x['ma'](q)))
 out=dict(classification='PUBLIC_AUTHORED_DEVELOPMENT_ONLY',count=len(rows),matches=sum(v['pass_'] for v in rows),rows=rows)
 (ROOT/'integration_results.json').write_text(json.dumps(out,ensure_ascii=False,indent=2));print(json.dumps({k:v for k,v in out.items() if k!='rows'}|{'failures':[v for v in rows if not v['pass_']]},ensure_ascii=False,indent=2))
 assert set(exp)=={v['id'] for v in rows} and out['count']==out['matches']
if __name__=='__main__':main()
