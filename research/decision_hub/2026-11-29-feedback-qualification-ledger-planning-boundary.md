# Feedback qualification, actual income ledger and planning boundary
2026-11-29. Baseline 05563bc3a2af30e6d193915f26d7fd4c53b17683; open PRs 63/62/61/60/59/54/52/51 checked. Read bounded-residual-correction-gate 0b4a892b4daf7c1b887dc93ca672797068d3da63, scope-qualified-residual-transfer 78baa41869cc982f067f36fe0e7de1e0702dd06f, rolling-plan-fixed-history-hard-commitment 738aec36d12469f3388a609c2d4a41d3eaf07718. Reuse earlier dual loss gate concept, adapt safety loss for income (overprediction rather than underprediction), focus on distinct eligibility for feedback and actual ledger and downstream planning. No general novelty claim.
## Contract
Two hypothetical historical income records. Baseline forecast 2 and fixed candidate 3 are assumed issued at day1 except post-outcome control. Occurrence day3; evaluation cutoff day5. Only selected action with observed current outcome, known by cutoff, both predictions issued before occurrence, current research purpose permission and same forecast scope enters paired evaluation. This experiment requires both fixed records, no complete-case selection. Latest corrected value replaces older observation, not forecast. Research permission revocation excludes feedback yet leaves independently authorized actual bookkeeping unchanged; separate ledger permission is assumed, not tested. Wrong forecast scope may still be legitimate cash receipt of same account. Unchosen action has no observed cash or feedback even though synthetic generator contains counterfactual test value. Future/late and missing outcomes excluded. Gate checks sum absolute error improvement strictly positive and income overprediction loss improvement nonnegative; finite synthetic diagnostic only, not training or future validity. Candidate chosen by researcher; no deployment. Weak comparator ignores qualification. 
Actual cash is current initial snapshot plus selected, known observed receipts (fixture assumes unique receipts, not already reflected; no double counting, no actual account). Future plan pays optional fee now and mandatory expense after future income; independently supplied hypothetical support [0,4], no probability. Guaranteed feasibility checks zero future income (monotonic), compared with all five values. Point forecast comparator uses candidate only if finite gate passes, baseline otherwise; optimistic PASS is not guaranteed feasible. Future support is independent of past residuals, no learned coverage claim. All data synthetic, no natural language, production, real user, independent evaluation, actual authorization or native ledger. Same researcher, overlapping and repeated parameter configurations; no independent sample count. Unique handoff/full dedup not verified.
```js
function experiment(){
 const o={cases:0,pairedEligible:0,gatePass:0,gateUnknown:0,gateReject:0,weakGateWithoutQualification:0,actualLedgerChecks:0,robustPlanningChecks:0,pointFalseGuarantee:0,pointFalseReject:0,gatePassUnsafePlan:0,gatePassNoPlanningChange:0,unobservedCounterfactuals:0,lateObservationExcluded:0,revokedResearchStillLedger:0,postOutcomeForecastExcluded:0};
 const modes=["eligible","unselected","late","revoked_research","post_outcome_forecast","wrong_scope","missing","corrected"];
 function row(mode,y,i){
  return {mode,id:i,selected:mode!=="unselected",observed:mode!=="missing",known:mode==="late"?6:3,occurred:3,baselineAt:1,candidateAt:mode==="post_outcome_forecast"?4:1,purpose:mode!=="revoked_research",scope:mode==="wrong_scope"?"other":"income",base:2,candidate:3,value:mode==="corrected"?y+1:y};
 }
 function eligible(x){return x.selected&&x.observed&&x.known<=5&&x.baselineAt<x.occurred&&x.candidateAt<x.occurred&&x.purpose&&x.scope==="income";}
 function ledger(rows,c){return c+rows.filter(x=>x.selected&&x.observed&&x.known<=5).reduce((s,x)=>s+x.value,0);}
 function gate(rows){
  if(!rows.every(eligible))return "UNKNOWN";
  let abs=0,over=0;
  for(let x of rows){abs+=Math.abs(x.value-x.base)-Math.abs(x.value-x.candidate);over+=Math.max(0,x.base-x.value)-Math.max(0,x.candidate-x.value);}
  return abs>0&&over>=0?"PASS":"REJECT";
 }
 // The candidate is a higher income forecast. Overprediction loss is the
 // safety diagnostic for income, unlike underprediction loss for expenses.
 for(let y=0;y<=4;y++)for(let z=0;z<=4;z++)for(let m of modes)for(let n of modes)for(let cash=0;cash<=3;cash++)for(let reserve=0;reserve<=1;reserve++)for(let fee=1;fee<=3;fee++)for(let due=1;due<=3;due++){
  let rows=[row(m,y,0),row(n,z,1)],status=gate(rows);
  const qual=[m,n].every(v=>v==="eligible"||v==="corrected");
  const actual=[y+(m==="corrected"),z+(n==="corrected")];
  let ref= !qual?"UNKNOWN":actual.reduce((s,v)=>s+Math.abs(v-2)-Math.abs(v-3),0)>0&&actual.reduce((s,v)=>s+Math.max(0,2-v)-Math.max(0,3-v),0)>=0?"PASS":"REJECT";
  if(status!==ref)throw Error("gate mismatch");
  o.cases++;o[status==="PASS"?"gatePass":status==="REJECT"?"gateReject":"gateUnknown"]++;
  o.pairedEligible+=+qual;
  let weak=gate(rows.map(x=>({...x,selected:true,observed:true,known:3,candidateAt:1,purpose:true,scope:"income"})));
  o.weakGateWithoutQualification+=+(weak==="PASS"&&status==="UNKNOWN");
  let bal=ledger(rows,cash);
  let direct=cash+actual.reduce((s,v,i)=>s+(["unselected","late","missing"].includes([m,n][i])?0:v),0);
  if(bal!==direct)throw Error("ledger mismatch");o.actualLedgerChecks++;
  o.unobservedCounterfactuals+=rows.filter(x=>!x.selected).length;
  o.lateObservationExcluded+=rows.filter(x=>x.known>5).length;
  o.revokedResearchStillLedger+=rows.filter(x=>!x.purpose&&x.selected&&x.observed&&x.known<=5).length;
  o.postOutcomeForecastExcluded+=rows.filter(x=>x.candidateAt>=x.occurred).length;
  // Qualified independent future income support [0,4]. Optional fee now,
  // mandatory due after income. Point forecast is never current cash.
  const feasible=income=>bal>=reserve&&bal-fee>=reserve&&bal-fee+income-due>=reserve;
  const robust=bal-fee>=reserve&&bal-fee-due>=reserve;
  const oracle=[0,1,2,3,4].every(feasible);
  if(robust!==oracle)throw Error("planning mismatch");o.robustPlanningChecks++;
  const point=feasible(status==="PASS"?3:2);
  o.pointFalseGuarantee+=+(point&&!robust);o.pointFalseReject+=+(!point&&robust);
  o.gatePassUnsafePlan+=+(status==="PASS"&&point&&!robust);
  o.gatePassNoPlanningChange+=+(status==="PASS"&&feasible(2)===feasible(3));
 }
 return o;
}
console.log(experiment())
```
Actual output {"cases":115200,"pairedEligible":7200,"gatePass":1800,"gateUnknown":108000,"gateReject":5400,"weakGateWithoutQualification":19008,"actualLedgerChecks":115200,"robustPlanningChecks":115200,"pointFalseGuarantee":26192,"pointFalseReject":0,"gatePassUnsafePlan":4,"gatePassNoPlanningChange":1800,"unobservedCounterfactuals":28800,"lateObservationExcluded":28800,"revokedResearchStillLedger":28800,"postOutcomeForecastExcluded":28800}. Counts per planning configuration; repeated feedback pairs, not independent histories. No training, merge, deployment or additional cost.