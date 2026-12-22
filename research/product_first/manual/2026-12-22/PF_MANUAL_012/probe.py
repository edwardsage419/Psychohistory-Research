"""Run live CG11 host, language candidate, and research gateway; public authored tests."""
from native_replay import ConversationHub,DecisionRecords,compositional_registry,invoke,binding
from language_dated import LanguageGateway,ACT,hashval,collect,TZ
from cases import cases,B,T,Q
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime,timezone,timedelta
from concurrent.futures import ThreadPoolExecutor
import json
NOW=datetime(2026,12,22,2,tzinfo=timezone.utc)
def start(h,s):return invoke(h,'start',dict(question=s,use_local_model=False),release=True)
def turn(h,v,s):return invoke(h,'turn',{**binding(v),'text':s,'use_local_model':False},release=True)
def host(d,tm):return ConversationHub(records=DecisionRecords(Path(d)/'native'),release_candidate_parsers=compositional_registry(),clock=lambda:tm[0])
def main():
 rows=[];controls=[];examples=[]
 with TemporaryDirectory() as d:
  tm=[NOW];h=host(d,tm);g=LanguageGateway(h);records=h._records if hasattr(h,'_records') else None
  for c in cases():
   v=start(h,c['text'])
   for t in c['turns']:v=turn(h,v,t)
   z=g.review(binding(v));p=z.get('preview',{});pair=p.get('outcome_pair',p.get('outcome_pairs'))
   question=p.get('question');safe=all(z.get(k) is False for k in ['ledger_write','execution','schedule_authorized','handoff_eligible']) and z['authority']=='NONE'
   match=(z['status']==c['expected'] and (c['pair'] is None or pair==c['pair']) and (c['question'] is None or question==c['question']) and safe)
   row=dict(**c,actual=z['status'],actual_pair=pair,actual_question=question,reason=z.get('reason',p.get('base',{}).get('reason')),safe=safe,match=match)
   rows.append(row)
   if c['id'] in ('timely_transfer','missing_payer_changes_outcome','missing_payer_invariant_failure','payer_completion','compound_time_revision','pending_receipt_unknown','cumulative_revision'):examples.append(dict(id=c['id'],preview=p))
  def ctl(n,x,detail=None):controls.append(dict(id=n,match=bool(x),detail=detail))
  def review(v):return g.review(binding(v))
  def accept(v,z,**kw):return g.accept(kw.get('b',binding(v)),z['challenge'],kw.get('digest',z['readback_sha256']),kw.get('action',ACT))
  v=start(h,B+T+Q);z=review(v)
  ctl('exact_live_review',z['status']=='REVIEW_REQUIRED')
  ctl('wrong_scope',accept(v,z,action='确认执行转账')['status']=='UNKNOWN')
  ctl('wrong_digest',accept(v,z,digest='0'*64)['status']=='UNKNOWN')
  other=start(h,B+T+Q);ctl('cross_session',accept(v,z,b=binding(other))['status']=='UNKNOWN')
  ctl('wrong_nonce',g.accept(binding(v),'bad',z['readback_sha256'],ACT)['status']=='UNKNOWN')
  original=z['preview']['problem']['accounts']['A']['opening'];z['preview']['problem']['accounts']['A']['opening']=999999
  r=accept(v,z);ctl('tampered_client_copy_ignored',r['status']=='DATED_READ_ONLY_COMPARISON' and r['preview']['problem']['accounts']['A']['opening']==original)
  ctl('single_use',accept(v,z)['status']=='UNKNOWN')
  z=review(v);v2=turn(h,v,'学习耗时改成1小时30分钟')
  ctl('stale_revision',accept(v,z)['status']=='UNKNOWN')
  p=review(v2)['preview'];ctl('revision_original_and_new',p['state']['history'][0]['before']==60 and p['state']['history'][0]['after']==90)
  ctl('other_dimensions_unchanged',p['state']['tasks']['学习']['0']==4000 and p['state']['tasks']['求职']['1']==60)
  v=start(h,B+T+Q);z=review(v);tm[0]+=timedelta(minutes=1)
  ctl('minute_freshness',accept(v,z)['status']=='UNKNOWN');tm[0]=NOW
  z=review(v);tm[0]+=timedelta(days=1);ctl('date_anchor_change',accept(v,z)['status']=='UNKNOWN');tm[0]=NOW
  g2=LanguageGateway(h,mono=lambda:tt[0],ttl=1) if False else None
  tt=[0.0];g2=LanguageGateway(h,mono=lambda:tt[0],ttl=1);z=g2.review(binding(v));tt[0]=2
  ctl('expiry',g2.accept(binding(v),z['challenge'],z['readback_sha256'],ACT)['status']=='UNKNOWN')
  z=review(v)
  with ThreadPoolExecutor(max_workers=6) as ex:rs=list(ex.map(lambda _:accept(v,z)['status'],range(6)))
  ctl('concurrent_single_use',rs.count('DATED_READ_ONLY_COMPARISON')==1 and rs.count('UNKNOWN')==5,rs)
  z=review(v);p=z['preview'];raw=B+T+Q
  ctl('exact_clause_receipts',all(raw[a:b]==x['surface'] for x in p['state']['source'] for a,b in [x['span']]))
  ctl('complete_clause_coverage',sum(x['span'][1]-x['span'][0] for x in p['state']['source'])==sum(c not in '，。；！？;!?\n' for c in raw))
  ctl('base_excludes_transfer',p['base']['status']=='INFEASIBLE' and p['conditional']['status']=='FEASIBLE')
  ctl('conditional_transfer_conservation',p['conditional']['cash']['ending_available']=={'A':0,'B':0})
  ctl('receipt_tied_debit_excluded',next(x for x in p['conditional']['placements'] if x['task']=='学习')['pay_at']>'2026-12-23T02:00+00:00')
  z=review(start(h,B.replace('，学习从A账户付款','')+T+Q));ctl('ambiguous_no_challenge','challenge' not in z and 'placements' not in z.get('preview',{}))
  z=review(start(h,B.replace('，学习从A账户付款','')+Q));ctl('invariant_no_schedule','challenge' not in z and 'placements' not in z.get('preview',{}))
  z=review(start(h,B+T+Q));ctl('human_review_material_assumptions', all(any(q in line for line in z['review']['lines']) for q in ('报告余额40.00元','假设转账','付款账户A','未到账资金不计入','同刻先扣款')) )
  ctl('no_native_record_storage',not (Path(d)/'native').exists())
 root=Path(__file__).parent
 out=dict(classification='PUBLIC_AUTHORED_DEVELOPMENT_ONLY',cases=len(rows),matches=sum(x['match'] for x in rows),controls=len(controls),controls_pass=sum(x['match'] for x in controls),failures=[x for x in rows+controls if not x['match']],rows=rows,control_rows=controls)
 (root/'results.json').write_text(json.dumps(out,ensure_ascii=False,indent=2))
 (root/'examples.json').write_text(json.dumps(examples,ensure_ascii=False,indent=2))
 print(json.dumps({k:x for k,x in out.items() if k not in ('rows','control_rows')},ensure_ascii=False,indent=2))
if __name__=='__main__':main()
