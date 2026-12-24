from natural_feedback import *
from probe13 import host,start,turn,B,Q
from native_replay import binding
from tempfile import TemporaryDirectory
from pathlib import Path
ROOT=Path(__file__).parent
def main():
 cases=json.loads((ROOT/'natural_contract.json').read_text());rows=[];controls=[]
 with TemporaryDirectory() as d:
  t=[datetime(2026,12,23,1,tzinfo=timezone.utc)];h=host(d,t);j=Journal(Path(d)/'journal.sqlite');a=j.grant('fictional',True);own='fictional';owners={}
  def new(text,owner=own):
   v=start(h,text);b=binding(v);owners[(b['session_id'],b['session_instance'])]=owner;return v
  def owns(who,b):return owners.get((b['session_id'],b['session_instance']))==who
  g=NaturalHistory(h,j,owns_session=owns)
  for key,text in [('single',B+Q),('multi',B.replace('我有700','我有1000').replace('余额700','余额1000').replace('和5小时，','和6小时，',1).replace('今天10点到15点','今天10点到16点').replace('方案甲包含阅读','方案甲包含阅读和写作')+Q)]:
   v=new(text);x=g.select_review(own,a,key,0,binding(v),'甲',SAVE);assert x['status']=='REVIEW_REQUIRED',x
   assert g.select_accept(own,a,x['challenge'],x['digest'],SAVE)['status']=='SAVED_FORECAST_ONLY'
  t[0]=datetime(2026,12,23,8,tzinfo=timezone.utc);at=t[0].isoformat()
  def review(v,rec='single',obs='public-obs'):return g.natural_review(own,a,rec,1,obs,at,binding(v))
  def accept(z,action=REPORT,digest=None):
   return g.natural_accept(own,a,z['challenge'],digest or z['digest'],action)
  before=j.view(own,a)
  for key,c in [('single',cases['cases']),('multi',cases['multi'])]:
   for name,text,w,m,n in c:
    z=review(new(text),key);q=z.get('review',{}).get('report',{}).get('values',{})
    actual=[z['status'],q.get('minor'),q.get('minutes')]
    rows.append(dict(id=name,text=text,record=key,expected=[w,m,n],actual=actual,pass_=actual==[w,m,n],reason=z.get('reason')))
  def ctl(name,ok):controls.append(dict(id=name,pass_=bool(ok)))
  ctl('no_write_on_any_review',j.view(own,a)==before)
  vv=new('阅读最后花了360人民币，实际用了160分钟');z=review(vv)
  r=z['review']['source']['receipts'];raw='阅读最后花了360人民币，实际用了160分钟'
  ctl('raw_quantity_spans',all(raw[a:b]==x['surface'] for x in r for a,b in [x['span']]))
  ctl('wrong_action',accept(z,'执行付款')['status']=='UNKNOWN')
  ctl('wrong_digest',accept(z,digest='0'*64)['status']=='UNKNOWN')
  vv2=turn(h,vv,'阅读实际用了150分钟')
  ctl('source_revision_invalidates',accept(z)['status']=='UNKNOWN')
  vv=new('阅读实际用了160分钟，写作实际花了480人民币');part=review(vv,'multi')
  ctl('partial_one_question',part['status']=='NEEDS_CLARIFICATION' and len(part['preview']['receipts'])==2 and bool(part['question']) and 'challenge' not in part)
  vv2=turn(h,vv,'写作实际用了100分钟');complete=review(vv2,'multi')
  ctl('complete_across_turns',complete['status']=='REVIEW_REQUIRED' and complete['review']['report']['values']['minutes']==260 and complete['review']['report']['values']['minor'] is None)
  vv=new('阅读实际用了160分钟');vv2=turn(h,vv,'实际花了360人民币')
  ctl('implicit_cross_turn_referent_rejected',review(vv2)['status']=='UNKNOWN')
  ctl('foreign_owner_source',review(new(raw,'other'))['status']=='UNKNOWN')
  vv=new(raw);z=review(vv);z['review']['report']['values']['minor']=0
  y=accept(z);ctl('server_values_and_save',y['status']=='SAVED_REPORTED_FEEDBACK_ONLY' and y['comparison']['cost_delta_minor']==-4000 and y['comparison']['time_delta_minutes']==-20)
  ctl('one_use',accept(z)['status']=='UNKNOWN')
  ctl('unchosen_outcome_unknown',y['comparison']['observed_counterfactual'] is None and y['comparison']['score_difference_interval'] is None)
  s=j.view(own,a)['state']['records']['single']['versions'][0]
  ctl('stored_only_self_report',s['observations'][0]['values']['minor']==36000 and s['observations'][0]['evidence'].startswith('native:') and s['forecast']['prediction']['minor']==40000)
  ctl('native_records_unchanged',not (Path(d)/'native').exists())
 res=dict(classification='PUBLIC_AUTHORED_DEVELOPMENT_ONLY',count=len(rows),matches=sum(x['pass_'] for x in rows),controls=len(controls),controls_pass=sum(x['pass_'] for x in controls),rows=rows,control_rows=controls)
 (ROOT/'natural_results.json').write_text(json.dumps(res,ensure_ascii=False,indent=2));print(json.dumps({**{k:v for k,v in res.items() if k not in ('rows','control_rows')},'failures':[x for x in rows+controls if not x['pass_']]},ensure_ascii=False,indent=2))
if __name__=='__main__':main()
