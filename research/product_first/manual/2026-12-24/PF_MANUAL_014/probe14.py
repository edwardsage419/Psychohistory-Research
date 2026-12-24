"""Actual CG11 host / PF13 comparison / synthetic local journal integration."""
from decision_history import *
from probe13 import host,start,turn,B,Q,H
from native_replay import binding
from pathlib import Path
from tempfile import TemporaryDirectory
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
NOW=datetime(2026,12,23,1,tzinfo=timezone.utc)
ROOT=Path(__file__).parent
def run():
 expected=dict(json.loads((ROOT/'contract_cases.json').read_text())['expectations']);rows=[]
 def ctl(name,actual,detail=None):
  rows.append(dict(id=name,expected=expected[name],actual=actual,pass_=actual==expected[name],detail=detail))
 with TemporaryDirectory() as d:
  t=[NOW];h=host(d,t);path=Path(d)/'local.sqlite';j=Journal(path);a=j.grant('synthetic-a',True);b=j.grant('synthetic-b',True);owners={}
  def owns(who,bnd):return owners.get((bnd['session_id'],bnd['session_instance']))==who
  def new(text,who='synthetic-a'):
   v=start(h,text);q=binding(v);owners[(q['session_id'],q['session_instance'])]=who;return v
  g=History(h,j,owns_session=owns)
  own='synthetic-a';v=new(B+Q)
  def sr(v=v,rec='goal',prior=0,choice='甲',action=SAVE,who=own,token=a,gg=g):
   return gg.select_review(who,token,rec,prior,binding(v),choice,action)
  def sa(z,action=SAVE,who=own,token=a,digest=None,gg=g):
   if 'challenge' not in z:return z
   return gg.select_accept(who,token,z['challenge'],digest or z['digest'],action)
  def status(x):return x['status']
  initial=j.view(own,a);z=sr();ctl('initial_review_no_write',status(z) if j.view(own,a)==initial else 'WROTE',z.get('reason'))
  ctl('wrong_action',status(sa(z,action='付款')))
  ctl('wrong_digest',status(sa(z,digest='0'*64)))
  ctl('cross_owner',status(sa(z,who='synthetic-b',token=b)))
  ctl('cross_owner_source_review',status(sr(who='synthetic-b',token=b,rec='steal')))
  ctl('foreign_token',status(sr(token=b)))
  z['review']['prediction']['minor']=0
  x=sa(z);ctl('mutated_client',status(x) if j.view(own,a)['state']['records'].get('goal',{}).get('versions',[{}])[0].get('forecast',{}).get('prediction',{}).get('minor')==40000 else 'CORRUPT',x.get('reason'))
  ctl('single_use',status(sa(z)))
  old=j.view(own,a);ctl('reopen','STORED' if Journal(path).view(own,a)==old else 'MISSING')
  ctl('no_native_write','UNCHANGED' if not (Path(d)/'native').exists() else 'WROTE')
  ctl('duplicate_session_other_id',status(sr(rec='other')))
  pending=new(B.replace('余额700','余额300')+'，A账户有400人民币未到账预计今天10:15到账'+Q)
  ctl('conditional_only',status(sr(pending,'pending')))
  unknown=new(B.replace('丙收益80','丙收益60到90')+H+Q)
  ctl('unknown_threshold',status(sr(unknown,'uncertain',choice='丙')))
  dom=new(B+Q);z=sr(dom,'dom',choice='丙');x=sa(z);ctl('dominated_user_choice',status(x),x.get('reason'))
  vv=new(B+Q);z=sr(vv,'stale');vv2=turn(h,vv,'阅读费用改成300人民币');ctl('stale_live_revision',status(sa(z)))
  z=sr(vv2,'clock');t[0]+=timedelta(minutes=1);ctl('stale_time',status(sa(z)));t[0]=NOW
  v2=turn(h,v,'阅读费用改成350人民币')
  ctl('wrong_record_revision',status(sr(v2,'goal',2,'甲',REPLACE)))
  z=sr(v2,'goal',1,'甲',REPLACE);x=sa(z,REPLACE);ctl('explicit_supersede_unused',status(x),x.get('reason'))
  after=j.view(own,a);ctl('prior_forecast_immutable','UNCHANGED' if after['state']['records']['goal']['versions'][0]==old['state']['records']['goal']['versions'][0] else 'CHANGED')
  obs_at='2026-12-23T07:00:00+00:00'
  vals={'minor':36000,'minutes':160,'score':None,'score_metric':None}
  def fr(rev=2,prior=0,kind='add',obs='fictional-report',values=vals,at=obs_at,evidence='explicit fictional self-report',record='goal',gg=g):
   return gg.feedback_review(own,a,record,rev,prior,kind,obs,values,at,evidence)
  def fa(z,action=REPORT,gg=g):
   if 'challenge' not in z:return z
   return gg.feedback_accept(own,a,z['challenge'],z['digest'],action)
  ctl('early_observation',status(fr()))
  t[0]=datetime(2026,12,23,8,tzinfo=timezone.utc)
  ctl('old_revision_feedback',status(fr(rev=1)))
  ctl('invalid_score',status(fr(values={**vals,'score':101,'score_metric':METRIC})))
  ctl('mismatched_score_metric',status(fr(values={**vals,'score':75,'score_metric':'different'})))
  ctl('missing_field',status(fr(values={'minor':36000,'minutes':160})))
  before=j.view(own,a);z=fr();ctl('feedback_review_no_write',status(z) if j.view(own,a)==before else 'WROTE',z.get('reason'))
  ctl('wrong_feedback_action',status(fa(z,'确认实际付款')))
  x=fa(z);ctl('feedback_save',status(x),x.get('reason'));c=x.get('comparison',{})
  ctl('known_deltas','MATCH' if c.get('cost_delta_minor')==1000 and c.get('time_delta_minutes')==-20 else 'BAD',c)
  ctl('unknown_score','UNKNOWN' if c.get('score_difference_interval') is None and c.get('assumed_opportunity_loss') is None else 'BAD')
  ctl('duplicate_report',status(fr()))
  ctl('duplicate_observation_across_record',status(fr(rev=1,record='dom')))
  ctl('correction_stale',status(fr(kind='correct',values={**vals,'score':75,'score_metric':METRIC})))
  f0=j.view(own,a)['state']['records']['goal']['versions'][-1]
  z=fr(prior=1,kind='correct',values={**vals,'score':75,'score_metric':METRIC});x=fa(z,CORRECT);ctl('correction_save',status(x),x.get('reason'))
  c=x.get('comparison',{});ctl('loss_bounds','MATCH' if c.get('score_difference_interval')==[-5,-5] and c.get('assumed_opportunity_loss',{}).get('bounds')==[5,5] else 'BAD',c)
  f1=j.view(own,a)['state']['records']['goal']['versions'][-1]
  ctl('prior_observation_immutable','UNCHANGED' if f1['observations'][0]==f0['observations'][0] and f1['forecast']==f0['forecast'] else 'CHANGED')
  ctl('no_counterfactual_observation','UNKNOWN' if c.get('observed_counterfactual') is None and c.get('causal_effect') is None else 'BAD')
  z=fr(prior=2,kind='withdraw',values=None);ctl('withdraw_review',status(z))
  x=fa(z,WITHDRAW);ctl('withdraw_save',status(x),x.get('reason'))
  ctl('withdraw_invalidates','UNKNOWN' if x.get('comparison') and all(y is None for y in x['comparison'].values()) else 'BAD')
  t[0]=NOW;v3=turn(h,v2,'阅读费用改成300人民币')
  ctl('supersede_after_actual',status(sr(v3,'goal',2,'甲',REPLACE)))
  # Different gateway instances and distinct nonces, same DB generation.
  race=new(B+Q);g2=History(h,Journal(path),owns_session=owns);z1=sr(race,'race',gg=g);z2=sr(race,'race',gg=g2)
  with ThreadPoolExecutor(max_workers=2) as pool:
   rr=list(pool.map(lambda q:status(sa(q[0],gg=q[1])),[(z1,g),(z2,g2)]))
  ctl('concurrent_save','ONE' if rr.count('SAVED_FORECAST_ONLY')==1 and rr.count('UNKNOWN')==1 else 'BAD',rr)
  t[0]=datetime(2026,12,23,8,tzinfo=timezone.utc)
  z1=fr(rev=1,record='race',obs='race-report',gg=g);z2=fr(rev=1,record='race',obs='race-report',gg=g2)
  with ThreadPoolExecutor(max_workers=2) as pool:
   rr=list(pool.map(lambda q:status(fa(q[0],gg=q[1])),[(z1,g),(z2,g2)]))
  ctl('concurrent_feedback','ONE' if rr.count('SAVED_REPORTED_FEEDBACK_ONLY')==1 and rr.count('UNKNOWN')==1 else 'BAD',rr)
  t[0]=NOW;rv=new(B+Q,who='synthetic-b');r=sr(rv,'revoked',who='synthetic-b',token=b);j.revoke('synthetic-b',b,True)
  ctl('revoked_grant',status(sa(r,who='synthetic-b',token=b)))
  rv=new(B+Q);z=sr(rv,'restart');ctl('restart_invalidates_nonce',status(sa(z,gg=History(h,Journal(path),owns_session=owns))))
  # Source ownership changes before accept. No prior consent remains effective.
  q=binding(rv);owners[(q['session_id'],q['session_instance'])]='synthetic-b'
  ctl('owner_binding_changed',status(sa(z)))
  # Durable rollback when audit insertion fails after state update.
  rr=new(B+Q);z=sr(rr,'rollback');before=j.view(own,a)
  with j.tx(True) as db: db.execute("CREATE TRIGGER fail_event BEFORE INSERT ON events BEGIN SELECT RAISE(ABORT,'test failure'); END")
  failed=sa(z)
  ctl('sql_audit_write_rollback','UNCHANGED' if failed['status']=='UNKNOWN' and j.view(own,a)==before else 'CHANGED')
  with j.tx(True) as db:db.execute('DROP TRIGGER fail_event')
  ctl('retry_after_rollback',status(sa(z)))
  # A changed journal generation invalidates an otherwise live source.
  rr=new(B+Q);rr2=new(B+Q);z1=sr(rr,'gen1');z2=sr(rr2,'gen2');sa(z1)
  ctl('generation_stale',status(sa(z2)))
  ctl('purge',status(j.purge(own,a,True)))
  try:j.view(own,a);deleted=False
  except ValueError:deleted=True
  with j.tx() as db:deleted=deleted and db.execute('SELECT COUNT(*) FROM events WHERE owner=?',(own,)).fetchone()[0]==0
  ctl('deleted_rows_absent','DELETED' if deleted else 'BAD')
  # Ensure no private tokens/nonces/session identifiers in result evidence.
 result=dict(classification='PUBLIC_AUTHORED_DEVELOPMENT_ONLY',count=len(rows),matches=sum(x['pass_'] for x in rows),rows=rows)
 assert set(x['id'] for x in rows)==set(expected)
 return result
if __name__=='__main__':
 r=run();(ROOT/'integration_results.json').write_text(json.dumps(r,ensure_ascii=False,indent=2));print(json.dumps({**{k:v for k,v in r.items() if k!='rows'},'failures':[x for x in r['rows'] if not x['pass_']]},ensure_ascii=False,indent=2))
