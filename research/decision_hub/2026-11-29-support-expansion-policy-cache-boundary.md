# Support expansion, policy witness invalidation and internal numerical cache
2026-11-29. Baseline 8fabde20c208c03e3edb32c213d822bfeb393b9a. Companion revisable-evidence-support-sunk-cost and earlier cross-revision-computation-reuse-publication. This follows up the earlier experiment's zero staleNarrowingPass count: that weak intersection had become empty after contradictory corrections, so it did not demonstrate stale PASS. This round isolates a nonempty narrowing followed by withdrawal, without contradictory correction.
Model: complete qualified base support, narrow on one of three binary questions, retract that restriction, change source version with same numeric inputs, revise fee A. Prospective irreversible investment, delayed gain, later requirement as earlier model. All per-world action pairs calculated with current numeric inputs; joint compatibility recomputed over full current support, and maximin final cash witness selected. Reference separately calculates optimal common initial choice and minimum final balance by group; matches status and objective. No actual payment, publication or source validation. Old witness missing a world is insufficient coverage, not necessarily infeasible; stalePass indicates old PASS but expanded support no longer guarantees feasible policy. Old FAIL may also become non-FAIL. Same numeric revision has identical internal result but requires a fresh authorized receipt in actual host.
Cache stores only synthetic pure numeric action pairs keyed by world and full numeric inputs; no personal data, no claim of permission to reuse revoked evidence or private cache. Source identity must be checked separately by host before deriving eligible inputs and releasing a fresh result. Cache key includes both fees even when unnecessary; full reference evaluates all current states, world computation count is hypothetical baseline work units, not timing or memory. No cross-process or concurrency test. Counts overlap prior grids and repeat transitions. No native app, external evidence, independent holdout, real user, method admission, training, merge, deployment or additional cost. Unique product handoff and full dedup not verified.
```js
function experiment(){
 const W=[[0,0],[0,1],[1,0],[1,1]], masks=[12,10,6];
 let o={grids:0,transitions:0,fullWorldComputations:0,selectiveWorldComputations:0,reusedWorldComputations:0,fullMatch:0,expansion:0,stalePass:0,staleFail:0,oldWitnessMissingWorld:0,unchangedSupportRevision:0,unchangedOutcomeRevision:0,feeChange:0,sourceChange:0};
 const assert=(x,m)=>{if(!x)throw Error(m)};
 function options(i,p){let [t,q]=W[i];let result=[];for(let j=0;j<3;j++)for(let z of [q,2]){
 let bal=p.c-(j?p.k:0);if(bal<p.r)continue;if(j===t+1)bal+=p.g;bal-=[p.a,p.b,p.a+p.b][z];if(bal>=p.r)result.push([j,z,bal]);
 }return result;}
 function summarize(mask,opts){
 let ids=[0,1,2,3].filter(i=>mask>>i&1);
 if(!ids.length)return {status:"CONFLICT",witness:null};
 if(ids.every(i=>!opts[i].length))return {status:"FAIL",witness:null};
 let best=null;
 function visit(index,chosen){if(index===ids.length){let score=Math.min(...chosen.map(x=>x[2]));if(!best||score>best.score)best={score,worlds:ids.slice(),actions:chosen.slice()};return;}
 let i=ids[index];for(let a of opts[i])if(chosen.every((v,l)=>a[0]===v[0]&&(W[i][0]!==W[ids[l]][0]||a[1]===v[1])))visit(index+1,chosen.concat([a]));}
 visit(0,[]);return {status:best?"PASS":"OPEN",witness:best};
 }
 // Separate analytical maximum guaranteed final balance, including structural information groups.
 function reference(mask,p){
  const S=W.filter((_,i)=>mask>>i&1);if(!S.length)return ["CONFLICT",null];
  let best=-Infinity,possible=false;
  for(let j=0;j<3;j++){
   let bal=p.c-(j?p.k:0);if(bal<p.r)continue;
   let vals=S.map(([t,q])=>bal+(j===t+1?p.g:0)-(S.some(([T,Q])=>T===t&&Q!==q)?p.a+p.b:[p.a,p.b][q]));
   if(Math.min(...vals)>=p.r)best=Math.max(best,Math.min(...vals));
   possible ||= S.some(([t,q])=>bal+(j===t+1?p.g:0)-[p.a,p.b][q]>=p.r);
  }
  return Number.isFinite(best)?["PASS",best]:[possible?"OPEN":"FAIL",null];
 }
 for(let root=1;root<16;root++)for(let c=0;c<=5;c++)for(let k=1;k<=2;k++)for(let g=0;g<=2;g++)for(let a=1;a<=2;a++)for(let b=1;b<=2;b++)for(let r=0;r<=1;r++){
  o.grids++;
  for(let q=0;q<3;q++)for(let val of [false,true]){
   let narrowed=root&(val?masks[q]:~masks[q]);if(!narrowed||narrowed===root)continue;
   const base={c,k,g,a,b,r};
   let cache=new Map(),prev=null;
   let states=[
    {mask:narrowed,p:base,version:1,source:1},
    {mask:root,p:base,version:2,source:2}, // retract the restriction
    {mask:root,p:base,version:3,source:3}, // same numeric state, changed source identity
    {mask:root,p:{...base,a:a+1},version:4,source:4} // revised fee A
   ];
   for(let [index,state] of states.entries()){
    const opts={};for(let i=0;i<4;i++)if(state.mask>>i&1){
     // Per-world option calculation depends only on the relevant specialized and universal fees;
     // universal involves both a and b. Source identity is deliberately not used in this
     // synthetic pure numeric cache; real authorized data access must be checked separately.
     let key=JSON.stringify([i,state.p]);o.fullWorldComputations++;
     if(cache.has(key)){opts[i]=cache.get(key);o.reusedWorldComputations++;}
     else{opts[i]=options(i,state.p);cache.set(key,opts[i]);o.selectiveWorldComputations++;}
    }
    let got=summarize(state.mask,opts),ref=reference(state.mask,state.p);
    assert(got.status===ref[0]&&(got.witness?.score??null)===ref[1],"oracle");o.fullMatch++;
    if(index){
     o.transitions++;
     if(state.mask&~prev.state.mask){o.expansion++;o.stalePass+=+(prev.got.status==="PASS"&&got.status!=="PASS");o.staleFail+=+(prev.got.status==="FAIL"&&got.status!=="FAIL");o.oldWitnessMissingWorld+=+(prev.got.witness!==null&&(state.mask&~prev.state.mask)!==0);}
     if(index===2){o.unchangedSupportRevision++;o.sourceChange++;assert(JSON.stringify(got)===JSON.stringify(prev.got),"same numeric revision");o.unchangedOutcomeRevision++;}
     if(index===3)o.feeChange++;
    }
    prev={state,got};
   }
  }
 }
 return o;
}
console.log(experiment())
```
Actual output {"grids":4320,"transitions":46656,"fullWorldComputations":145152,"selectiveWorldComputations":82944,"reusedWorldComputations":62208,"fullMatch":62208,"expansion":15552,"stalePass":2360,"staleFail":340,"oldWitnessMissingWorld":10056,"unchangedSupportRevision":15552,"unchangedOutcomeRevision":15552,"feeChange":15552,"sourceChange":15552}.