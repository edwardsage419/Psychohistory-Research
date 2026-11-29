# Frozen candidate evaluation, subsequent audit and observation correction
2026-11-29. Baseline 4684a2d8322c5481868e05f5937a7b2221bfa4d1. Companion feedback-qualification-ledger-planning-boundary, prior bounded-residual-correction-gate and scope-qualified-residual-transfer. Narrow extension: fixed candidate selection, disjoint subsequent gate and later audit, then re-evaluation of corrected acceptance observations, income vs expense safety direction. No novel statistical theory claim.
## Contract
Synthetic residuals in {-2,-1,0,1,2}, six records split in ordered disjoint pairs (development, acceptance, later audit). Baseline fixed; candidate offsets -1/+1, no model training or production update. For expense safety loss = underprediction; for income = overprediction. Improvement in absolute error strictly positive and directional loss nonnegative required in both windows. Candidate selection uses development pair alone; freeze offset before acceptance and audit. Offsets chosen by finite comparison, ties deterministic. All possible synthetic sequences enumerated; no probability weighting or actual chronological records. The holdout and audit are synthetic partitions, not independently collected data. Audit rejection shows later finite evidence no longer supports earlier gate; not statistical degradation or real user risk. Correction replaces one acceptance observation with other possible residual; immutable forecast and selected candidate retained. Recompute gate; withdrawal makes fixed-pair qualification unknown, not substitute remaining row. Qualification controls test duplicate, missing, stale and withdrawn records, not actual authorization storage. No automatic rollback executed; future host must separately revoke candidate qualification, issue a new receipt and require authorization before any production change. Same researcher and assumptions, two loss expressions share semantics. Grid chosen by researcher, no real user, external data, raw language, native route, device performance, independent evaluation, unique recent handoff or full dedup. No training, production modification, PR merge, deployment or additional cost.
```js
function study(){
 const o={sequences:0,developmentSelected:0,acceptancePass:0,acceptanceRejected:0,auditPass:0,auditReject:0,auditStrictWorse:0,developmentReuseOverstates:0,correctionCases:0,correctionInvalidates:0,withdrawalInvalidates:0,qualificationControls:0,referenceChecks:0};
 const R=[-2,-1,0,1,2];
 function evaluate(rs,d,kind){
  let a=0,s=0;for(let r of rs){a+=Math.abs(r)-Math.abs(r-d);s+=kind==="expense"?Math.max(0,r)-Math.max(0,r-d):Math.max(0,-r)-Math.max(0,d-r);}
  return [a,s];
 }
 function ref(rs,d,kind){
  let baseline=rs.map(r=>[Math.abs(r),kind==="expense"?Math.max(r,0):Math.max(-r,0)]),cand=rs.map(r=>[Math.abs(r-d),kind==="expense"?Math.max(r-d,0):Math.max(d-r,0)]);
  return [0,1].map(i=>baseline.reduce((s,x)=>s+x[i],0)-cand.reduce((s,x)=>s+x[i],0));
 }
 function gate(rs,d,kind){let [a,b]=evaluate(rs,d,kind),q=ref(rs,d,kind);if(a!==q[0]||b!==q[1])throw Error("loss mismatch");o.referenceChecks++;return a>0&&b>=0}
 // Candidate choice fixed on development only, acceptance and later audit disjoint.
 for(let kind of ["income","expense"])for(let a of R)for(let b of R)for(let c of R)for(let d of R)for(let e of R)for(let f of R){
  o.sequences++;
  let dev=[a,b],accept=[c,d],audit=[e,f];
  let candidates=[-1,1].filter(x=>gate(dev,x,kind)).sort((x,y)=>evaluate(dev,y,kind)[0]-evaluate(dev,x,kind)[0]||x-y);
  if(!candidates.length)continue;
  o.developmentSelected++;let delta=candidates[0];
  let ok=gate(accept,delta,kind);
  if(!ok){o.acceptanceRejected++;o.developmentReuseOverstates++;continue;}
  o.acceptancePass++;
  let next=gate(audit,delta,kind);
  o.auditPass+=+next;o.auditReject+=+!next;
  o.auditStrictWorse+=+(evaluate(audit,delta,kind)[0]<0);
  // Replace one acceptance observation with a corrected observation.
  // Keep forecast version and candidate unchanged; evaluate new record set.
  for(let v of R){if(v===c)continue;o.correctionCases++;o.correctionInvalidates+=+!gate([v,d],delta,kind);}
  // Fixed pair requirement: loss of either approved outcome makes gate unknown.
  // This is a qualification rule control, not a simulated actual authorization operation.
  let rows=[{id:1,current:true,allowed:true},{id:2,current:true,allowed:true}];
  function qualified(x){return x.length===2&&new Set(x.map(t=>t.id)).size===2&&x.every(t=>t.current&&t.allowed)}
  if(!qualified(rows))throw Error("positive control");
  for(let i=0;i<2;i++){let changed=rows.map((x,j)=>({...x,allowed:i!==j}));if(qualified(changed))throw Error("revoke");o.withdrawalInvalidates++;}
  for(let bad of [[rows[0],rows[0]],[rows[0]], [rows[0],{...rows[1],current:false}]]){if(qualified(bad))throw Error("qualification");o.qualificationControls++;}
 }
 return o;
}
console.log(study())
```
Actual output {"sequences":31250,"developmentSelected":10000,"acceptancePass":1600,"acceptanceRejected":8400,"auditPass":256,"auditReject":1344,"auditStrictWorse":576,"developmentReuseOverstates":8400,"correctionCases":6400,"correctionInvalidates":4800,"withdrawalInvalidates":3200,"qualificationControls":4800,"referenceChecks":80500}. Counts include repeated pair combinations, not independent histories. developmentReuseOverstates counts selected on development but failed acceptance. correctionCases are per accepted sequence four alternative replacement values; invalidation denotes new finite gate failure. withdrawalInvalidates counts both single-record controls per accepted sequence.