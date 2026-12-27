from replan import *
from probe15 import NOW,basis,ts
from probe13 import host,start,turn,B,Q
from native_replay import binding
from tempfile import TemporaryDirectory
from pathlib import Path
ROOT=Path(__file__).parent
def st(x):return x['status']
TEXT='阅读，本次已付350元，本次已工作150分钟，剩余费用不超过50元，剩余工时不超过60分钟，退款50元未到账，尚未完成'
def main():
 exp=json.loads((ROOT/'contract_cases.json').read_text())['cases'];rows=[]
 def ck(k,v,detail=None):rows.append(dict(id=k,expected=exp[k],actual=v,pass_=exp[k]==v,detail=detail))
 def match(k,b,d=None):ck(k,'MATCH' if b else 'BAD',d)
 def setup(d,cls=UnifiedHistory):
  t=[NOW];h=host(d,t);path=Path(d)/'journal.sqlite';j=Journal(path);o='fixture';tok=j.grant(o,True);oth=j.grant('other',True);owners={}
  owns=lambda w,b:owners.get((b['session_id'],b['session_instance']))==w;mono=[0.];g=cls(h,j,owns_session=owns,mono=lambda:mono[0])
  def state():return j.view(o,tok)
  def ss():return state()['state']
  def save(r,choice='甲',text=B+Q):
   v=start(h,text);b=binding(v);owners[b['session_id'],b['session_instance']]=o
   q=g.select_review(o,tok,r,0,b,choice,SAVE);assert st(q)=='REVIEW_REQUIRED',q
   a=g.select_accept(o,tok,q['challenge'],q['digest'],SAVE);assert st(a)=='SAVED_FORECAST_ONLY',a
   return v
  def ent(r,l='阅读',c='read'):return dict(record=r,revision=1,tasks={l:c},accounts={'A':'wallet'},events={},scope=NEW_SCOPE)
  def action(q,func,a,gg=None,token=tok,who=o,dig=None):
   if 'challenge' not in q:return q
   return getattr(gg or g,func)(who,token,q['challenge'],dig or q['digest'],a)
  def reserve(bid,es):
   q=g.portfolio_review(o,tok,bid,es);assert st(q)=='REVIEW_REQUIRED',q
   a=action(q,'portfolio_accept',RESERVE);assert st(a)=='RESEARCH_RESERVED_ONLY',a
  read=save('a');alias=save('alias')
  writing=B.replace('写作要500人民币和2小时','写作要500人民币和1小时').replace('今天10点到15点','今天13点到15点')+Q
  save('b','乙',writing)
  nxt=B.replace('培训要600人民币和4小时','培训要0人民币和15分钟').replace('今天10点到15点','今天14点45分到15点')+Q
  save('extra','丙',nxt)
  bs=basis(100000,cashcap=90000,receipts=[dict(id='pending:refund',account='wallet',minor=5000,at=ts(11),kind='PENDING_EXTERNAL_RECEIPT')])
  q=g.basis_review(o,tok,bs,0);assert st(action(q,'basis_accept',BASIS))=='BASIS_RECORDED_ONLY'
  reserve('reading',[ent('a'),ent('alias')]);reserve('writing',[ent('b','写作','write')])
  return locals()
 def request(id,move=(('reading','read'),('writing','write')),links=(),source=None):
  return dict(id=id,scope=FLEX,movable=[list(x) for x in move],links=[[list(a),list(b)] for a,b in links],source=source)
 READ=('reading','read');WRITE=('writing','write');link=[(READ,WRITE)]
 def cf(x,text,id,amount,payment=None,work=None,refund=None,remaining=None,gg=None):
  g=gg or x['g'];v=g.draft_report(x['o'],x['tok'],text);assert v['status']=='DRAFT_ONLY',v
  return dict(id=id,generation=v['journal_generation'],basis_hash=v['basis_hash'],source_hash=v['source_hash'],scope=CONFIRM18,accounts={'wallet':dict(opening=amount,reserve=0,basis='account:'+id,currency='CNY')},payment=payment,work=work,refund=refund,remaining=remaining)
 def unpaid():return dict(schedule='UNSCHEDULED',start=None,end=None)
 def first(x,gg=None):
  g=gg or x['g'];x['t'][0]=clock(ts(12,30))
  c=cf(x,TEXT,'first',65000,dict(receipt='bank:reading1',at=ts(10)),dict(segment='work:first',start=ts(10),end=ts(12,30)),remaining=unpaid(),gg=g)
  z=g.report_review(x['o'],x['tok'],TEXT,c);a=x['action'](z,'report_accept',REPORT18,g);assert st(a)=='REPORTED_SEGMENTS_RECONCILED_ONLY',a
  return a
 def legacy_first(x):
  x['t'][0]=clock(ts(12,30));g=x['g']
  r=dict(id='legacy-part',prior=1,as_of=ts(12,30),scope=WINDOW,accounts={'wallet':dict(opening=65000,reserve=0,basis='legacy',currency='CNY')},
   cash=[dict(kind='PAY',bundle='reading',task='read',receipt='bank:reading1',account='wallet',minor=35000,at=ts(10),scope=PAID,evidence='fiction')],
   work=[dict(bundle='reading',task='read',segment='work:first',start=ts(10),end=ts(12,30),scope=WORK,evidence='fiction')],
   updates=[dict(bundle='reading',task='read',status='PARTIAL',scope=PART,evidence='fiction',remaining=dict(minor=5000,minutes=60,**unpaid()))])
  z=g.advance_review(x['o'],x['tok'],r);a=x['action'](z,'advance_accept',ADVANCE);assert st(a)=='SEGMENTS_RECONCILED_REPORTED_ONLY',a
 def rr(x,r,g=None):return (g or x['g']).replan_review(x['o'],x['tok'],r)
 def ra(x,q,g=None,act=REPLAN,**kw):return x['action'](q,'replan_accept',act,g,**kw)
 with TemporaryDirectory() as d:
  x=setup(d);g=x['g'];ss=x['ss'];state=x['state'];tok=x['tok'];o=x['o'];t=x['t'];j=x['j'];action=x['action']
  p=port(ss());original={bid:deepcopy(row['placements']) for bid,row in p['bundles'].items()};snapshots={bid:deepcopy(row['source_snapshot']) for bid,row in p['bundles'].items()}
  frozen={k:deepcopy(v['versions'][0]['forecast']) for k,v in ss()['records'].items()}
  match('capture_sources_atomic',all(row['source_snapshot']['method']=='RESERVATION_ATOMIC_CAPTURE' for row in p['bundles'].values()))
  match('source_manifest_immutable',all(v['digest']==hashval(v['descriptors']) for v in snapshots.values()))
  ck('cycle_infeasible',st(rr(x,request('cycle-before',links=link+[(WRITE,READ)]))))
  pure=ss();z,v=replan_transition(pure,request('recovery-pure',links=link),t[0],g.snapshots(pure,o));assert v['status']=='FEASIBLE'
  port(z).setdefault('reconciliation',registry(port(z)))['epoch']=dict(basis=port(z)['basis']['id'],cash_cap=50000,time_cap=300,through=port(z)['basis']['through'])
  port(z)['basis']['cash_cap']=50000;rec=recovery18(z,t[0])
  match('linked_recovery_protects_predecessor',rec['status']=='OPTIONS_ONLY' and [v['defer'] for v in rec['options']]==[['writing']],rec)
  t[0]=clock(ts(12,30));v=g.draft_report(o,tok,TEXT)
  match('draft_source',v['status']=='DRAFT_ONLY' and len(v['fields'])==6 and v['target']['task']=='read')
  c=cf(x,TEXT,'first',65000,dict(receipt='bank:reading1',at=ts(10)),dict(segment='work:first',start=ts(10),end=ts(12,30)),remaining=unpaid())
  before=state();q=g.report_review(o,tok,TEXT,c)
  match('report_preview_readonly',st(q)=='REVIEW_REQUIRED' and before==state(),q)
  ck('report_wrong_action',st(action(q,'report_accept','execute payment')));ck('report_wrong_digest',st(action(q,'report_accept',REPORT18,dig='0'*64)));ck('report_wrong_owner',st(action(q,'report_accept',REPORT18,token=x['oth'],who='other')))
  ck('report_stale_generation',st(g.report_review(o,tok,TEXT,{**c,'generation':c['generation']-1})))
  ck('report_stale_hash',st(g.report_review(o,tok,TEXT,{**c,'source_hash':'0'*64})))
  ck('report_bad_work_duration',st(g.report_review(o,tok,TEXT,{**c,'work':{**c['work'],'end':ts(12)}})))
  badtext=TEXT.replace('剩余工时不超过60分钟','还需工作60分钟')
  cb=cf(x,badtext,'bad',65000,c['payment'],c['work'],remaining=unpaid())
  ck('report_missing_upper_bound',st(g.report_review(o,tok,badtext,cb)))
  ck('report_pending_not_credit',st(g.report_review(o,tok,TEXT,{**c,'refund':dict(receipt='bank:refund',at=ts(12),ref_payment='bank:reading1',pending_id='pending:refund')})))
  ck('report_wrong_balance',st(g.report_review(o,tok,TEXT,{**c,'accounts':{'wallet':{**c['accounts']['wallet'],'opening':70000}}})))
  ck('report_scope_required',st(g.report_review(o,tok,TEXT,{**c,'scope':'unknown'})))
  with j.tx(True) as db:db.execute("CREATE TRIGGER fail_report BEFORE INSERT ON events BEGIN SELECT RAISE(ABORT,'fault'); END")
  match('report_atomic_fault',st(action(q,'report_accept',REPORT18))=='UNKNOWN' and before==state())
  with j.tx(True) as db:db.execute('DROP TRIGGER fail_report')
  out=action(q,'report_accept',REPORT18);assert st(out)=='REPORTED_SEGMENTS_RECONCILED_ONLY',out
  match('report_saved',out['remaining']['caps']==dict(cash_spent=35000,time_spent=150,cash_remaining=55000,time_remaining=150))
  match('report_pending_excluded',len(port(ss())['basis']['receipts'])==1 and out['remaining']['cash_delta']=={'wallet':-35000})
  ck('report_replay',st(action(q,'report_accept',REPORT18)))
  e=port(ss())['report_bindings'][0]['evidence'];match('report_spans_persist',e['source_hash']==hashval(TEXT) and all('text' not in z for z in e['fields']) and e['pending_refund_excluded'])
  match('unscheduled_no_fake_slot',out['remaining']['status']=='REPLAN_REQUIRED' and next(x for x in out['remaining']['held'] if x['task']=='read')['start'] is None)
  ck('unscheduled_blocks_new',st(g.portfolio_review(o,tok,'extra',[x['ent']('extra','培训','extra')])))
  ck('move_requires_scope',st(rr(x,{**request('bad'),'scope':'unknown'})))
  ck('move_requires_all_unscheduled',st(rr(x,request('bad',[WRITE]))))
  ck('unknown_task',st(rr(x,request('bad',[('reading','fake')]))))
  ck('text_unknown_alias',st(g.text_replan_review(o,tok,'重新安排未知','bad')))
  before=state();q=g.text_replan_review(o,tok,'重新安排阅读','text')
  match('text_replan_preview',st(q)=='REVIEW_REQUIRED' and before==state(),q)
  match('locked_write_kept',q['review']['changes']==[dict(bundle='reading',task='read',before=None,after=[utcstamp(clock(ts(14))),utcstamp(clock(ts(15)))])],q['review'].get('changes'))
  ck('locked_dependency_infeasible',st(rr(x,request('locked',[READ],link))))
  ck('worked_successor_dependency',st(rr(x,request('cycle',links=link+[(WRITE,READ)]))))
  # Modify live original session; frozen exact source snapshot remains usable.
  turn(x['h'],x['read'],'阅读费用改成350人民币')
  q=rr(x,request('move',links=link));match('source_changed_but_frozen',st(q)=='REVIEW_REQUIRED',q)
  match('all_move_feasible',st(q)=='REVIEW_REQUIRED' and [(z['task'],z['start'],z['end']) for z in q['review']['placements']]==[('read',utcstamp(clock(ts(12,30))),utcstamp(clock(ts(13,30)))),('write',utcstamp(clock(ts(13,30))),utcstamp(clock(ts(14,30))))],q)
  match('replan_preview_no_write',before==state())
  ck('replan_wrong_action',st(ra(x,q,act='execute')));ck('replan_wrong_digest',st(ra(x,q,dig='0'*64)));ck('replan_foreign_owner',st(ra(x,q,token=x['oth'],who='other')))
  with j.tx(True) as db:db.execute("CREATE TRIGGER fail_replan BEFORE INSERT ON events BEGIN SELECT RAISE(ABORT,'fault'); END")
  match('replan_atomic_fault',st(ra(x,q))=='UNKNOWN' and before==state())
  with j.tx(True) as db:db.execute('DROP TRIGGER fail_replan')
  a=ra(x,q);assert st(a)=='RESEARCH_REPLANNED_ONLY',a
  match('replan_commit',a['solution']['optimal'] and len(a['solution']['changes'])==2 and not a['execution'] and not a['resource_ledger_write'])
  ck('replan_replay',st(ra(x,q)))
  match('old_forecasts_preserved',all(v['versions'][0]['forecast']==frozen[k] for k,v in ss()['records'].items()))
  match('all_costs_time_preserved',[(v['task'],v['minor'],v['minutes']) for v in held(ss())]==[('read',5000,60),('write',50000,60)])
  ck('cross_link_cannot_cancel',st(g.cancel_review(o,tok,'writing')))
  match('cross_link_persisted',port(ss())['replan_links']==[[uid(*READ),uid(*WRITE)]])
  ck('replan_id_reuse',st(rr(x,request('move',links=link))))
  # After replan, further actual within newly authorized residual beyond original end is accepted.
  t[0]=clock(ts(13));small='阅读，本次已工作30分钟，剩余费用不超过50元，剩余工时不超过30分钟，尚未完成'
  c=cf(x,small,'second',65000,work=dict(segment='work:second',start=ts(12,30),end=ts(13)),remaining=dict(schedule='SCHEDULED',start=ts(13),end=ts(13,30)))
  before2=state();q=g.report_review(o,tok,small,c);match('partial_user_confirmation_no_write',st(q)=='REVIEW_REQUIRED' and before2==state(),q)
  out=action(q,'report_accept',REPORT18);match('partial_after_replan',st(out)=='REPORTED_SEGMENTS_RECONCILED_ONLY' and out['remaining']['caps']['time_spent']==180 and next(z for z in held(ss()) if z['task']=='read')['end']==utcstamp(clock(ts(13,30))),out)
  match('original_witness_immutable',port(ss())['bundles']['reading']['original_placements']==original['reading'] and registry(port(ss()))['items'][uid(*READ)]['forecast_placement']==original['reading'][0])
  t[0]=clock(ts(13,30));text='阅读，本次已付50元，本次已工作30分钟，已完成'
  c=cf(x,text,'third',60000,payment=dict(receipt='bank:reading2',at=ts(13,15)),work=dict(segment='work:third',start=ts(13),end=ts(13,30)))
  out=action(g.report_review(o,tok,text,c),'report_accept',REPORT18)
  match('completed_after_replan',st(out)=='REPORTED_SEGMENTS_RECONCILED_ONLY' and out['remaining']['caps']==dict(cash_spent=40000,time_spent=210,cash_remaining=50000,time_remaining=90) and len(held(ss()))==1,out)
  z=g.portfolio_review(o,tok,'extra',[x['ent']('extra','培训','extra')]);ck('new_plan_uses_residual',st(z),z.get('reason'));ck('new_reservation',st(action(z,'portfolio_accept',RESERVE)))
  match('restart_state',Journal(x['path']).view(o,tok)==state())
  t[0]=clock(ts(13,45));ck('stale_basis',st(rr(x,request('stale',[WRITE]))))
 with TemporaryDirectory() as d:
  x=setup(d);first(x);g=x['g'];t=x['t'];t[0]=clock(ts(12,45))
  text='阅读，退款50元已到账'
  c=cf(x,text,'refund',70000,refund=dict(receipt='bank:refund',at=ts(12,40),ref_payment='bank:reading1',pending_id='pending:refund'))
  bad=deepcopy(c);bad['refund']['ref_payment']='bank:unknown'
  ck('refund_wrong_original',st(g.report_review(x['o'],x['tok'],text,bad)))
  q=g.report_review(x['o'],x['tok'],text,c);out=x['action'](q,'report_accept',REPORT18)
  match('received_refund_report',st(out)=='REPORTED_SEGMENTS_RECONCILED_ONLY' and out['remaining']['caps']['cash_spent']==30000 and out['remaining']['caps']['time_spent']==150 and out['remaining']['settled_pending_ids']==['pending:refund'] and len(held(x['ss']()))==2,out)
  match('progress_link_aware',st(g.progress(x['o'],x['tok']))=='PROGRESS_ONLY')
 with TemporaryDirectory() as d:
  x=setup(d,SegmentHistory);legacy_first(x);g=UnifiedHistory(x['h'],x['j'],owns_session=x['owns'])
  q=rr(x,request('legacy',links=link),g);a=ra(x,q,g)
  match('legacy_exact_replay',st(a)=='RESEARCH_REPLANNED_ONLY' and all(v['source_snapshot']['method']=='EXACT_HISTORICAL_REPLAY' for v in port(x['ss']())['bundles'].values()),a)
 with TemporaryDirectory() as d:
  x=setup(d,SegmentHistory);legacy_first(x);turn(x['h'],x['read'],'阅读费用改成350人民币');g=UnifiedHistory(x['h'],x['j'],owns_session=x['owns'])
  ck('legacy_changed_source',st(rr(x,request('legacy',links=link),g)))
 with TemporaryDirectory() as d:
  x=setup(d);g=x['g'];first(x);q=rr(x,request('stoplink',links=link));assert st(ra(x,q))=='RESEARCH_REPLANNED_ONLY'
  text='阅读，已停止';c=cf(x,text,'stop',65000)
  out=x['action'](g.report_review(x['o'],x['tok'],text,c),'report_accept',REPORT18)
  match('dependency_stop_invalidates',st(out)=='REPORTED_SEGMENTS_RECONCILED_ONLY' and out['remaining']['status']=='REPLAN_REQUIRED' and uid(*WRITE) in out['remaining']['invalidated_schedules'],out)
  match('dependency_no_release',len(held(x['ss']()))==1 and held(x['ss']())[0]['minor']==50000 and out['remaining']['caps']['cash_spent']==35000)
  ck('dependency_blocked_replan',st(rr(x,request('blocked',[WRITE]))))
  x['t'][0]=clock(ts(14,30));text='写作，本次已付500元，本次已工作60分钟，已完成'
  c=cf(x,text,'actual-despite-stop',15000,payment=dict(receipt='bank:writing',at=ts(13,30)),work=dict(segment='work:despite-stop',start=ts(13,30),end=ts(14,30)))
  out=x['action'](g.report_review(x['o'],x['tok'],text,c),'report_accept',REPORT18)
  match('observed_dependency_deviation_retained',st(out)=='REPORTED_SEGMENTS_RECONCILED_ONLY' and out['remaining']['caps']['cash_spent']==85000 and out['remaining']['actual_dependency_alerts']==[dict(work_segment='work:despite-stop',predecessor=list(READ),successor=list(WRITE),status='PREDECESSOR_COMPLETION_UNPROVEN_AT_WORK_START')],out)
  match('dependency_alert_persistent',len(g.progress(x['o'],x['tok'])['progress']['actual_dependency_alerts'])==1)
 with TemporaryDirectory() as d:
  x=setup(d);first(x);s=x['ss']();snap=x['g'].snapshots(s,x['o']);r=request('short',links=link)
  bad=deepcopy(s);registry(port(bad))['epoch']['cash_cap']=80000
  _,v=replan_transition(bad,r,x['t'][0],snap);ck('replan_resource_shortfall',v['status'])
  bad=deepcopy(snap);bad['reading']['digest']='0'*64
  try:replan_transition(s,r,x['t'][0],bad);v='BAD'
  except ValueError:v='UNKNOWN'
  ck('snapshot_tamper',v)
  # Stale valid review after an unrelated ordinary report writes journal generation.
  q=rr(x,request('future',links=link));assert st(q)=='REVIEW_REQUIRED',q
  text='阅读，退款50元未到账' # no reconcilable source event: use ordinary authorized feedback instead
  z=x['g'].feedback_review(x['o'],x['tok'],'a',1,0,'add','report',dict(minor=35000,minutes=150,score=None,score_metric=None),utcstamp(x['t'][0]),'fixture')
  assert st(x['action'](z,'feedback_accept',REPORT))=='SAVED_REPORTED_FEEDBACK_ONLY'
  ck('stale_replan_review',st(ra(x,q)))
  # real stale report review: another generation update after valid report preview.
  t=x['t'];c=cf(x,'阅读，已停止','future-report',65000);q2=x['g'].report_review(x['o'],x['tok'],'阅读，已停止',c);assert st(q2)=='REVIEW_REQUIRED',q2
  z=x['g'].feedback_review(x['o'],x['tok'],'alias',1,0,'add','report-b',dict(minor=0,minutes=0,score=None,score_metric=None),utcstamp(t[0]),'fixture')
  assert st(x['action'](z,'feedback_accept',REPORT))=='SAVED_REPORTED_FEEDBACK_ONLY'
  ck('stale_report_review',st(x['action'](q2,'report_accept',REPORT18)))
  q3=x['g'].report_review(x['o'],x['tok'],'阅读，已停止',cf(x,'阅读，已停止','revoked',65000));x['j'].revoke(x['o'],x['tok'],True)
  ck('report_revoked',st(x['action'](q3,'report_accept',REPORT18)))
 ck('search_limit_unknown',solve_domains({'a':[0,1],'b':[0,1]},{'a':1,'b':1},{'a':None,'b':None},{'a','b'},[],1)['status'])
 ck('search_limit_witness',solve_domains({'a':[0,1],'b':[0,1]},{'a':1,'b':1},{'a':None,'b':None},{'a','b'},[],3)['status'])
 j=dict(classification='PUBLIC_AUTHORED_DEVELOPMENT_ONLY',count=len(rows),matches=sum(v['pass_'] for v in rows),rows=rows)
 (ROOT/'integration_results.json').write_text(json.dumps(j,ensure_ascii=False,indent=2));print(json.dumps({k:v for k,v in j.items() if k!='rows'}|{'failures':[v for v in rows if not v['pass_']]},ensure_ascii=False,indent=2))
 assert set(exp)=={v['id'] for v in rows},(set(exp)-{v['id'] for v in rows},{v['id'] for v in rows}-set(exp));assert j['count']==j['matches']
if __name__=='__main__':main()
