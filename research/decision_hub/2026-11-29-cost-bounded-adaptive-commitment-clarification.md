# Cost-bounded adaptive clarification before commitment
2026-11-29. Baseline 7f5fd80445f0a66a76bf82b48e6aee7bb7c25080. Companion correlated-gain-commitment-clarification. Same finite four-world model, initial irreversible choice and later type disclosure; requirement hidden until after later action unless inferred by qualified prior information. Research candidate authority NONE. Builds on existing adaptive-clarification-port-guarantees and correlated-interpretation-question-separation in V08_RESEARCH_INTEGRATION; novelty limited to terminal feasibility/possibility and weighted question scheduling in this particular joint resource model; no general novelty claim.
A leaf is PASS if a common nonanticipating policy exists; FAIL only if every individual world is infeasible even with foresight; otherwise OPEN. FAIL thus denotes stronger universal impossibility, not simply absence of a robust policy. Three hypothetical reliable binary questions: gain type, requirement type, equality/difference of the two types. All answers assumed available before irreversible investment, partition only existing qualified support, no action to acquire information modeled. Costs are arbitrary integer query burden units (not money or seconds); minimize worst-path total cost, no probability. Dynamic recurrence V(S)=0 on terminal; otherwise min over nontrivial splits of q cost+max(V(S0),V(S1)). Each split reduces support, so termination. Reference separately enumerates compatible per-world action pairs for terminal status, then all adaptive trees and combinations of child tree costs. Greedy baseline balances largest child size, then smaller immediate cost, then question index. Query availability, answer uncertainty, evidence qualification, real cognitive burden and usability not established. Full identification via first two questions ensures a terminal leaf. Correlation question optional; cannot assume user can answer it. No actual user, native entry, public facts or independent acceptance.
```js
function study(){
 const W=[[0,0],[0,1],[1,0],[1,1]], qs=[w=>w[0],w=>w[1],w=>w[0]^w[1]];
 const stats={grids:0,terminalPass:0,terminalFail:0,unresolved:0,budgetCases:0,oneUnit:0,twoUnits:0,threeOrMore:0,greedyWorse:0,maxGap:0,correlationQuestionStrictlyImproves:0,referenceMismatch:0};
 for(let root=1;root<16;root++)for(let cash=0;cash<=5;cash++)for(let k=1;k<=2;k++)for(let gain=0;gain<=3;gain++)for(let a=1;a<=2;a++)for(let b=1;b<=2;b++)for(let reserve=0;reserve<=1;reserve++){
  const worlds=m=>W.filter((_,i)=>m>>i&1);
  const options=W.map(([t,q])=>[0,1,2].flatMap(j=>[q,2].filter(z=>cash-(j?k:0)>=reserve&&cash-(j?k:0)+(j===t+1?gain:0)-[a,b,a+b][z]>=reserve).map(z=>[j,z])));
  function direct(m){
   const ids=W.map((_,i)=>i).filter(i=>m>>i&1);
   if(ids.every(i=>options[i].length===0))return "FAIL";
   function walk(i,prev){
    if(i===ids.length)return true;
    const t=ids[i],type=W[t][0];
    return options[t].some(([j,z])=>prev.every(([J,Z],l)=>j===J&&(W[ids[l]][0]!==type||z===Z))&&walk(i+1,prev.concat([[j,z]])));
   }
   return walk(0,[])?"PASS":"OPEN";
  }
  function formula(m){
   const S=worlds(m);
   const fits=(j,t,q,universal)=>cash-(j?k:0)>=reserve&&cash-(j?k:0)+(j===t+1?gain:0)-(universal?a+b:[a,b][q])>=reserve;
   if(S.every(([t,q])=>![0,1,2].some(j=>fits(j,t,q,false))))return "FAIL";
   return [0,1,2].some(j=>S.every(([t,q])=>fits(j,t,q,S.some(w=>w[0]===t&&w[1]!==q))))?"PASS":"OPEN";
  }
  const states=Array.from({length:16},(_,i)=>i?formula(i):null);
  const refs=Array.from({length:16},(_,i)=>i?direct(i):null);
  if(states.some((v,i)=>v!==refs[i]))throw Error("terminal mismatch");
  stats.grids++;
  if(states[root]==="PASS"){stats.terminalPass++;continue}
  if(states[root]==="FAIL"){stats.terminalFail++;continue}
  stats.unresolved++;
  function split(m,q){let x=0,y=0;W.forEach((w,i)=>{if(m>>i&1){if(qs[q](w))y|=1<<i;else x|=1<<i}});return [x,y]}
  const pc=m=>m.toString(2).replace(/0/g,"").length;
  for(let costs of [[1,1,1],[1,2,1],[2,1,1],[1,1,3],[2,2,1],[2,3,2],[3,2,2],[3,3,3]]){
   function dp(m,limit,memo){
    if(states[m]!=="OPEN")return 0;
    if(memo.has(m))return memo.get(m);
    let best=Infinity;
    for(let q=0;q<limit;q++){let [x,y]=split(m,q);if(x&&y)best=Math.min(best,costs[q]+Math.max(dp(x,limit,memo),dp(y,limit,memo)))}
    memo.set(m,best);return best;
   }
   // Independent reference: enumerate every possible adaptive tree, including
   // each pair of child trees, and take minimum worst branch cost.
   function trees(m){
    if(refs[m]!=="OPEN")return [0];
    const out=[];
    for(let q=0;q<3;q++){let [x,y]=split(m,q);if(x&&y)for(let A of trees(x))for(let B of trees(y))out.push(costs[q]+Math.max(A,B));}
    return out;
   }
   function greedy(m){
    if(states[m]!=="OPEN")return 0;
    const choices=[0,1,2].map(q=>({q,parts:split(m,q)})).filter(x=>x.parts.every(Boolean));
    choices.sort((x,y)=>Math.max(...x.parts.map(pc))-Math.max(...y.parts.map(pc))||costs[x.q]-costs[y.q]||x.q-y.q);
    const v=choices[0];return costs[v.q]+Math.max(...v.parts.map(greedy));
   }
   const opt=dp(root,3,new Map()),ref=Math.min(...trees(root)),g=greedy(root),plain=dp(root,2,new Map());
   if(opt!==ref||opt>g||opt>plain)throw Error("tree mismatch");
   stats.budgetCases++;stats.oneUnit+=+(opt===1);stats.twoUnits+=+(opt===2);stats.threeOrMore+=+(opt>=3);
   stats.greedyWorse+=+(g>opt);stats.maxGap=Math.max(stats.maxGap,g-opt);stats.correlationQuestionStrictlyImproves+=+(opt<plain);
  }
 }
 return stats;
}
console.log(study())
```
Actual output {"grids":5760,"terminalPass":3256,"terminalFail":1692,"unresolved":812,"budgetCases":6496,"oneUnit":3540,"twoUnits":1908,"threeOrMore":1048,"greedyWorse":2072,"maxGap":3,"correlationQuestionStrictlyImproves":1664,"referenceMismatch":0}. Repeated same 5760 parameter grids and eight synthetic cost profiles only on OPEN; no independent sample inflation. All status comparisons across all nonempty subsets checked; tree optimality against direct enumeration. No timing/resource claim. Researcher chose question set, costs and model. Unique recent product handoff and repository-wide dedup not verified. No production modification, training, merge, deployment or additional cost.