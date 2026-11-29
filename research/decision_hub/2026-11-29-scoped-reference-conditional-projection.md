# Scoped reference binding for conditional mathematical projection
2026-11-29. Baseline ffb9cf4cf1ee5ec44e3314414754515015193148; PR63 head 734686980b19da9291bdd08b67d4e2519c011acf; open PRs 63/62/61/60/59/54/52/51. Read conditional-relation-candidate b463ab5f4d0037258158f5180a5cd348ab059db0, conditional-relation-candidate-evaluation fd22d6e5bca32e71e78fc049db3e83099b25e394, native-obligation-coverage-repair-probe 6a324da4da28724c287c6c29ec1dcee3c4bfa357. Reuse condition implication and complete support ideas. Narrow new experiment: distinguish quantity identities by option, period, metric, unit and bind occurrence-level reference to a snapshot. No general parser novelty or repository-wide dedup.
## Contract
Explicit narrow template with two metric occurrences: if named/ordered option's budget this/next month exceeds 1/2, then another named/ordered option's budget this/next month must not exceed 1/2. "前者/后者" require exactly two ordered entity IDs; "它" unbound in this fixture. Real salience, discourse and language semantics not inferred. Full-string grammar in JS, original scalar spans checked. Current host owns option order, IDs, instance/revision/grant and periods; M0/M1 synthetic fixed calendar slots, not actual date resolution. Candidate NONE. Confirmed binding is exact structural tuple, not auth/security. Reorder invalidates old confirmation; old stored key is immutable historical meaning, not silently re-resolved. Explicit carry-forward/alias migration not implemented. Missing entity or required evidence unknown. Host supplied complete point worlds assumed, no probability, no source qualification. Same metric is not same quantity; exact same scoped key reuses the same value. INACTIVE/PASS/FAIL/POSSIBLE are rule truth statuses, not overall decision feasibility. Comparison reference independently indexes numeric vector from intended synthetic labels and periods, directly counts implication failures. Weak baseline assigns effect the guard's budget value, representing one incorrect metric-only collapse; does not imply existing native code does this. Point grid all four integer-valued scoped variables 0..3; joint sets sampled deterministic masks, not exhaustive over 256 worlds or independent real data. Mutation of span rejected by full reparsing; scope comparisons are fixture identity checks, not actual security. No connection to preceding Python candidate or native host executed.
## Actual JS execution
```js
function study(){
 const O={baseInputs:0,parsed:0,unknownReference:0,distinctBinding:0,sharedBinding:0,pointChecks:0,worldSetChecks:0,weakMetricFalsePass:0,weakMetricFalseFail:0,weakMetricOther:0,missingEvidenceUnknown:0,oldConfirmationRejected:0,reorderKeepsConfirmedTarget:0,newReferenceChangesTarget:0,removedEntityUnknown:0,wrongSourceSpanRejected:0};
 const names={甲方案:"A",乙方案:"B"}, periods={本月:"M0",下月:"M1"};
 const refs=["甲方案","乙方案","前者","后者","它"], times=["本月","下月"];
 const assert=(x,msg)=>{if(!x)throw Error(msg)};
 const canonical=x=>JSON.stringify(x);
 function parse(raw){
  const chars=Array.from(raw);const m=/^如果(甲方案|乙方案|前者|后者|它)(本月|下月)预算超过([12])元，那么(甲方案|乙方案|前者|后者|它)(本月|下月)预算不得超过([12])元。$/.exec(raw);
  if(!m)return null;
  let a=Array.from("如果").length,b=a+Array.from(m[1]+m[2]+"预算超过"+m[3]+"元，那么").length;
  return {raw,atoms:[{ref:m[1],period:m[2],n:+m[3],op:">",span:[a,a+Array.from(m[1]).length]},{ref:m[4],period:m[5],n:+m[6],op:"<=",span:[b,b+Array.from(m[4]).length]}],authority:"NONE"};
 }
 function bind(candidate,ctx){
  if(!candidate||canonical(candidate)!==canonical(parse(candidate.raw)))return null;
  let keys=[];
  for(let atom of candidate.atoms){
   if(Array.from(candidate.raw).slice(...atom.span).join("")!==atom.ref)return null;
   let id=names[atom.ref]??(atom.ref==="前者"&&ctx.order.length===2?ctx.order[0]:atom.ref==="后者"&&ctx.order.length===2?ctx.order[1]:null);
   if(!id||!ctx.entities.includes(id))return null;
   keys.push([id,periods[atom.period],"budget","CNY"]);
  }
  return {candidate,keys,instance:ctx.instance,revision:ctx.revision,grant:ctx.grant,order:ctx.order.slice(),authority:"NONE"};
 }
 function evaluate(bound,ctx,confirmed,worlds){
  if(!bound||canonical(bound)!==canonical(bind(bound.candidate,ctx))||canonical(confirmed)!==canonical([bound,"HARD"])||!worlds.length)return "UNKNOWN";
  let yes=false,no=false,active=false;
  for(let w of worlds){
   let [a,b]=bound.keys.map(k=>w[canonical(k)]);
   if(!Number.isInteger(a)||!Number.isInteger(b)||a<0||b<0)return "UNKNOWN";
   let g=a>bound.candidate.atoms[0].n,e=b<=bound.candidate.atoms[1].n;
   active ||= g;yes ||= !g||e;no ||= g&&!e;
  }
  return !active?"INACTIVE":!no?"PASS":!yes?"FAIL":"POSSIBLE";
 }
 const ctx={instance:"s",revision:1,grant:1,entities:["A","B"],order:["A","B"]};
 const keys=["A","B"].flatMap(id=>["M0","M1"].map(t=>canonical([id,t,"budget","CNY"])));
 for(let ar of refs)for(let br of refs)for(let at of times)for(let bt of times)for(let x of [1,2])for(let y of [1,2]){
  O.baseInputs++;
  let raw=`如果${ar}${at}预算超过${x}元，那么${br}${bt}预算不得超过${y}元。`;
  let p=parse(raw);assert(p,"parse");O.parsed++;
  let bound=bind(p,ctx);let refId=s=>s==="甲方案"||s==="前者"?"A":s==="乙方案"||s==="后者"?"B":null;
  if(!refId(ar)||!refId(br)){assert(!bound,"ambiguous");O.unknownReference++;continue;}
  assert(bound,"bound");let c=[bound,"HARD"],aidx=(refId(ar)==="A"?0:2)+(at==="本月"?0:1),bidx=(refId(br)==="A"?0:2)+(bt==="本月"?0:1);
  assert(canonical(bound.keys.map(canonical))===canonical([keys[aidx],keys[bidx]]),"binding");
  if(aidx===bidx)O.sharedBinding++;else O.distinctBinding++;
  let vals=[],points=[];
  function status(rows){
   let G=rows.map(v=>v[aidx]>x),E=rows.map(v=>v[bidx]<=y);
   let count=G.filter((g,i)=>g&&!E[i]).length;
   return !G.some(Boolean)?"INACTIVE":count===0?"PASS":count===rows.length?"FAIL":"POSSIBLE";
  }
  for(let n=0;n<256;n++){
   let v=[n%4,(n>>2)&3,(n>>4)&3,(n>>6)&3],w=Object.fromEntries(keys.map((k,i)=>[k,v[i]]));
   let got=evaluate(bound,ctx,c,[w]);assert(got===status([v]),"point");O.pointChecks++;
   // weak key collapses all budgets to guard's value; point test only.
   let weak=v[aidx]<=x?"INACTIVE":v[aidx]<=y?"PASS":"FAIL";
   if(weak!==got){if(["PASS","INACTIVE"].includes(weak)&&got==="FAIL")O.weakMetricFalsePass++;else if(weak==="FAIL"&&["PASS","INACTIVE"].includes(got))O.weakMetricFalseFail++;else O.weakMetricOther++;}
   vals.push(v);points.push(w);
  }
  for(let mask=1;mask<16;mask++){
   let indices=[0,85,170,255].map((n,i)=>((mask>>i)&1)?(n+17*aidx+3*bidx)%256:null).filter(i=>i!==null);
   assert(evaluate(bound,ctx,c,indices.map(i=>points[i]))===status(indices.map(i=>vals[i])),"joint");O.worldSetChecks++;
  }
  let missing={...points[0]};delete missing[keys[bidx]];assert(evaluate(bound,ctx,c,[missing])==="UNKNOWN","missing");O.missingEvidenceUnknown++;
  let tampered=JSON.parse(canonical(p));tampered.atoms[0].span[0]++;assert(!bind(tampered,ctx),"span");O.wrongSourceSpanRejected++;
  let next={...ctx,revision:2,order:["B","A"]},rebound=bind(p,next);
  for(let revised of [next,{...ctx,grant:2},{...ctx,instance:"t"}]){assert(evaluate(bound,revised,c,[points[0]])==="UNKNOWN","old");O.oldConfirmationRejected++;}
  // A confirmed referent is historical identity, never re-resolved by presentation reorder.
  // Carry-forward requires explicit host migration; this prototype only tests old binding
  // persistence and rejects stale confirmation above.
  assert(canonical(bound.keys)===canonical([JSON.parse(keys[aidx]),JSON.parse(keys[bidx])]),"immutable meaning");O.reorderKeepsConfirmedTarget++;
  if(canonical(rebound.keys)!==canonical(bound.keys))O.newReferenceChangesTarget++;
  let gone={...ctx,revision:2,entities:ctx.entities.filter(z=>z!==refId(ar))};assert(!bind(p,gone),"deleted entity");O.removedEntityUnknown++;
 }
 return O;
}
console.log(study())
```
Observed {"baseInputs":400,"parsed":400,"unknownReference":144,"distinctBinding":192,"sharedBinding":64,"pointChecks":65536,"worldSetChecks":3840,"weakMetricFalsePass":768,"weakMetricFalseFail":9216,"weakMetricOther":0,"missingEvidenceUnknown":256,"oldConfirmationRejected":768,"reorderKeepsConfirmedTarget":256,"newReferenceChangesTarget":192,"removedEntityUnknown":256,"wrongSourceSpanRejected":256}. falsePass includes weak INACTIVE vs true FAIL, falseFail converse; counts synthetic cases, not real user incident rates. ReorderKeepsConfirmedTarget tests unchanged stored historical object, not successful migration. No real user, open NLU, independent holdout, actual source qualification, full native integration, complete handoff verification or environment check. Researcher selected labels, grammar, comparison and grid. No production modification, training, merge, deployment or added expense.