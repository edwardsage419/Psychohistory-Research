"""Actual CG11 host on public authored test cases, no third party inference."""
from native_replay import ConversationHub,DecisionRecords,compositional_registry,invoke,binding
from option_trial import OptionGateway,ACT,hashval
from cases13 import cases,B,Q,H
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime,timezone,timedelta
from concurrent.futures import ThreadPoolExecutor
import json
NOW=datetime(2026,12,23,2,tzinfo=timezone.utc)
def host(d,t):return ConversationHub(records=DecisionRecords(Path(d)/'native'),release_candidate_parsers=compositional_registry(),clock=lambda:t[0])
def start(h,s):return invoke(h,'start',dict(question=s,use_local_model=False),release=True)
def turn(h,v,s):return invoke(h,'turn',{**binding(v),'text':s,'use_local_model':False},release=True)
def main():
 rows=[];controls=[];examples=[]
 with TemporaryDirectory() as d:
  t=[NOW];h=host(d,t);g=OptionGateway(h)
  for c in cases():
   v=start(h,c['text'])
   for x in c['turns']:v=turn(h,v,x)
   z=g.review(binding(v));p=z.get('preview',{});base=p.get('base') or {};cond=p.get('conditional') or {}
   keep=sorted(base.get('retained',[]));alt=sorted(cond.get('retained',[]));unk=sorted(base.get('unresolved',[]))
   safe=z.get('authority')=='NONE' and all(z.get(k) is False for k in ('ledger_write','execution','schedule_authorized','handoff_eligible'))
   ok=(z['status']==c['status'] and (c['keep'] is None or keep==c['keep']) and (c['conditional'] is None or alt==c['conditional']) and unk==c['unresolved'] and (c['question'] is None or p.get('question')==c['question']) and (c['affine'] is None or c['affine']==base.get('affine_intervals')) and safe)
   rows.append(dict(**c,actual=z['status'],actual_keep=keep,actual_conditional=alt,actual_unknown=unk,actual_question=p.get('question'),reason=z.get('reason',p.get('reason')),safe=safe,match=ok))
   if c['id'] in ('equal_score_no_preference','rate_interval_across_break_even','pending_external_separate','threshold_overlap_unknown','cross_turn_unknown_repaired','cross_turn_task_duration'):
    examples.append(dict(id=c['id'],preview=p,review=z.get('review')))
  def ctl(n,v,detail=None):controls.append(dict(id=n,match=bool(v),detail=detail))
  def review(v):return g.review(binding(v))
  def accept(v,z,**kw):return g.accept(kw.get('b',binding(v)),z['challenge'],kw.get('sha',z['readback_sha256']),kw.get('action',ACT))
  v=start(h,B+H+Q);z=review(v)
  ctl('source_review',z['status']=='REVIEW_REQUIRED')
  ctl('wrong_action',accept(v,z,action='确认支付')['status']=='UNKNOWN')
  ctl('wrong_sha',accept(v,z,sha='0'*64)['status']=='UNKNOWN')
  other=start(h,B+Q);ctl('cross_session',accept(v,z,b=binding(other))['status']=='UNKNOWN')
  z['preview']['rows'][0]['minor']=0
  x=accept(v,z);ctl('untrusted_client_mutation',x['status']=='READ_ONLY_COMPARISON' and x['preview']['rows'][0]['minor']!=0)
  ctl('one_use',accept(v,z)['status']=='UNKNOWN')
  z=review(v);v2=turn(h,v,'阅读费用改成300人民币')
  ctl('revision_invalidates',accept(v,z)['status']=='UNKNOWN')
  r=review(v2)['preview'];ctl('shared_revision_scope',r['impacted']['0']==['甲'] and next(x for x in r['rows'] if x['id']=='甲')['minor']==30000 and next(x for x in r['rows'] if x['id']=='乙')['minor']==50000)
  v=start(h,B.replace('方案甲包含阅读','方案甲包含阅读和写作').replace('我有700','我有900').replace('余额700','余额900')+Q);v2=turn(h,v,'写作费用改成450人民币')
  p=review(v2)['preview'];ctl('shared_task_invalidates_both',p['impacted']['0']==['乙','甲'] and p['costs']['甲']['minor']==85000 and p['costs']['乙']['minor']==45000)
  v=start(h,B+Q);z=review(v);t[0]+=timedelta(minutes=1)
  ctl('clock_cutoff_invalidates',accept(v,z)['status']=='UNKNOWN');t[0]=NOW
  z=review(v);t[0]+=timedelta(days=1);ctl('date_anchor_invalidates',accept(v,z)['status']=='UNKNOWN');t[0]=NOW
  timer=[0.0];g2=OptionGateway(h,mono=lambda:timer[0],ttl=1);z=g2.review(binding(v));timer[0]=2
  ctl('nonce_expiry',g2.accept(binding(v),z['challenge'],z['readback_sha256'],ACT)['status']=='UNKNOWN')
  z=review(v)
  with ThreadPoolExecutor(max_workers=6) as ex:rr=list(ex.map(lambda _:accept(v,z)['status'],range(6)))
  ctl('concurrent_one_use',rr.count('READ_ONLY_COMPARISON')==1 and rr.count('UNKNOWN')==5,rr)
  raw=B+Q;p=review(v)['preview'];ctl('source_span_exact_and_complete',all(raw[a:b]==x['surface'] for x in p['state']['source'] for a,b in [x['span']]) and sum(x['span'][1]-x['span'][0] for x in p['state']['source'])==sum(c not in '，。；！？;!?\n' for c in raw))
  ctl('no_pooled_alternatives',all(r['problem']['accounts']['A']['opening']==70000 for r in p['rows']) and len(p['rows'])==3)
  p=review(start(h,B.replace('丙收益80','丙收益60到90')+H+Q))['preview']
  ctl('unknown_gate_no_witness',next(r for r in p['rows'] if r['id']=='丙')['base_result']['placements']==[])
  p=review(start(h,B.replace('余额700','余额300')+'，A账户有400人民币未到账预计今天10:15到账'+Q))['preview']
  ctl('conditional_never_current',p['base']['retained']==[] and sorted(p['conditional']['retained'])==['乙','甲'])
  v=start(h,B.replace('我有700','我有1300').replace('和5小时，','和8小时，',1).replace('余额700','余额1300').replace('今天10点到15点','今天10点到18点').replace('方案甲包含阅读','方案甲包含阅读和写作').replace('方案乙包含写作','方案乙包含写作和培训')+'，写作依赖阅读'+Q)
  z=review(v);v2=turn(h,v,'写作前置任务从阅读改成培训');p=review(v2)['preview']
  ctl('edge_switch_shared_dependency',p['impacted']['0']==['乙','甲'] and p['state']['deps']==[['写作','培训']] and next(x for x in p['rows'] if x['id']=='甲')['base']=='INFEASIBLE' and next(x for x in p['rows'] if x['id']=='乙')['base']=='FEASIBLE')
  ctl('edge_switch_stale_review',accept(v,z)['status']=='UNKNOWN')
  z=review(start(h,B+H+'，每省1小时愿意多花50人民币到150人民币'+Q))
  ctl('human_readback_material_scope',all(any(q in line for line in z['review']['lines']) for q in ('报告余额700.00元','收益门槛70分','付款账户A','50.00元至150.00元','可能最优','不会执行')))
  ctl('native_record_storage_absent',not (Path(d)/'native').exists())
 root=Path(__file__).parent;res=dict(classification='PUBLIC_AUTHORED_DEVELOPMENT_ONLY',count=len(rows),matches=sum(r['match'] for r in rows),controls=len(controls),controls_pass=sum(x['match'] for x in controls),failures=[r for r in rows+controls if not r['match']],rows=rows,control_rows=controls)
 (root/'results.json').write_text(json.dumps(res,ensure_ascii=False,indent=2));(root/'examples.json').write_text(json.dumps(examples,ensure_ascii=False,indent=2));print(json.dumps({k:v for k,v in res.items() if k not in ('rows','control_rows')},ensure_ascii=False,indent=2))
if __name__=='__main__':main()
