# Abstention-bounded clarification with explicit query exhaustion
2026-11-29. Baseline 04f50de55137d65375af7645e3625fc370f91bfb; open PRs 63/62/61/60/59/54/52/51. Read prior cost-bounded-adaptive-commitment-clarification blob db5c0c5b0fbc533378b3d4eea49dcd6c031af3ba and correlated-gain-commitment-clarification 4b14090c1e9728069a281944c770d57b41b9c638. Reuse their four-world model and terminal PASS/FAIL/OPEN; no new language parser. New contribution: bounded refusal/unknown response and remaining-question state; distinguish diagnosis from action guarantee.
## Model and correctness
At each query, a truthful qualified binary answer narrows support or an unavailable/ambiguous/unqualified answer leaves support unchanged. In this model abstention consumes the query and its abstract cost, and no repeat is allowed in the same revision. At most e abstentions along any path is a hypothetical availability assumption, not a property of users. Without such a guarantee all questions may fail; OPEN remains OPEN. Conflict (empty intersection) must stop and request evidence review, not become vacuous PASS; contradictions in real observations may require reopening support rather than merely intersecting. No actual input parser or conflict handler executed; the counters below count empty hypothetical branches, not validated conflict rejection. Unknown branch invariant is an algebraic identity, not a production test.
Minimize worst-case total query burden until terminal PASS (one common implementable policy) or FAIL (all worlds individually impossible). V(S,Q,e)=min over nontrivial splits q of cost(q)+max of child values for each possible truthful answer, and, if e>0, V(S,Q without q,e-1). Terminal cost zero; exhausted OPEN is infinity. Available set decreases strictly; no loops. Exhaustive budget feasibility oracle enumerates possible questions and checks every child using remaining budget. Shares terminal states and branch masks; different cost calculation, not independent researcher. No probability, no automatic recommendation, no monetary costs, no user experience claim. The finite count for e=0 should equal earlier OPEN profiles, a regression. e=3 permits all three questions unanswered; unresolved cannot be guaranteed to terminate with a conclusive result. Cases overlap prior grid.
## Actual JS execution
```js
function study(){
 const W=[[0,0],[0,1],[1,0],[1,1]], masks=[12,10,6];
 const out={grids:0,open:0,profiles:0,checks:0,finite:[0,0,0,0],withinBudget:Array.from({length:4},()=>[0,0,0]),greedyWorse:0,unknownBranches:0,naiveGuaranteeLost:0,maxFiniteExtra:0,contradictionsRejected:0};
 const assert=(x,m)=>{if(!x)throw Error(m)};
 const bits=m=>m.toString(2).replace(/0/g,"").length;
 for(let root=1;root<16;root++)for(let c=0;c<=5;c++)for(let k=1;k<=2;k++)for(let g=0;g<=3;g++)for(let a=1;a<=2;a++)for(let b=1;b<=2;b++)for(let r=0;r<=1;r++){
  out.grids++;
  const opts=W.map(([t,q])=>[0,1,2].flatMap(j=>[q,2].filter(z=>c-(j?k:0)>=r&&c-(j?k:0)+(j===t+1?g:0)-[a,b,a+b][z]>=r).map(z=>[j,z])));
  const states=[null];
  for(let m=1;m<16;m++){
   const ids=W.map((_,i)=>i).filter(i=>m>>i&1);
   function walk(i,prior){if(i===ids.length)return true;return opts[ids[i]].some(([j,z])=>prior.every(([J,Z],l)=>j===J&&(W[ids[l]][0]!==W[ids[i]][0]||z===Z))&&walk(i+1,prior.concat([[j,z]])))}
   states.push(ids.every(i=>!opts[i].length)?"FAIL":walk(0,[])?"PASS":"OPEN");
  }
  if(states[root]!=="OPEN")continue;
  out.open++;
  for(let costs of [[1,1,1],[1,2,1],[2,1,1],[1,1,3],[2,2,1],[2,3,2],[3,2,2],[3,3,3]]){
   out.profiles++;
   const memo=new Map();
   function solve(m,avail,e){
    if(states[m]!=="OPEN")return 0;
    const key=[m,avail,e].join(":");if(memo.has(key))return memo.get(key);
    let best=Infinity;
    for(let q=0;q<3;q++)if(avail>>q&1){
     let x=m&masks[q],y=m&~masks[q];if(!x||!y)continue;
     let next=avail&~(1<<q);
     let v=costs[q]+Math.max(solve(x,next,e),solve(y,next,e),e?solve(m,next,e-1):0);
     best=Math.min(best,v);
    }
    memo.set(key,best);return best;
   }
   // Budget reference: exhaustive action/answer tree feasibility, no cost recurrence.
   function can(m,remaining,questions,e){
    if(states[m]!=="OPEN")return true;
    return questions.some(q=>{
     if(costs[q]>remaining)return false;
     const x=m&masks[q],y=m&~masks[q];if(!x||!y)return false;
     const rest=questions.filter(i=>i!==q);
     const replies=[[x,e],[y,e]];if(e)replies.push([m,e-1]);
     return replies.every(([s,n])=>can(s,remaining-costs[q],rest,n));
    });
   }
   let base=solve(root,7,0);
   for(let e=0;e<=3;e++){
    const v=solve(root,7,e);out.finite[e]+=+Number.isFinite(v);
    if(e===1){out.naiveGuaranteeLost+=+(!Number.isFinite(v));if(Number.isFinite(v))out.maxFiniteExtra=Math.max(out.maxFiniteExtra,v-base);}
    assert(e===0||v>=solve(root,7,e-1),"abstention monotonicity");
    for(let budget=0;budget<=costs.reduce((x,y)=>x+y,0);budget++){
     assert((v<=budget)===can(root,budget,[0,1,2],e),"budget reference");out.checks++;
    }
    for(let [i,B] of [1,2,3].entries())out.withinBudget[e][i]+=+(v<=B);
   }
   // Unknown consumes question; never alters support. A qualified answer
   // whose intersection is empty must be treated as conflict, not PASS.
   for(let q=0;q<3;q++){
    let children=[root&masks[q],root&~masks[q]];
    out.unknownBranches++;
    assert((root&root)===root,"unknown must preserve support");
    out.contradictionsRejected+=children.filter(x=>!x).length;
   }
  }
 }
 return out;
}
console.log(study())
```
Observed {"grids":5760,"open":812,"profiles":6496,"checks":168896,"finite":[6496,6496,704,0],"withinBudget":[[3540,5448,6400],[0,1456,2820],[0,0,88],[0,0,0]],"greedyWorse":0,"unknownBranches":19488,"naiveGuaranteeLost":0,"maxFiniteExtra":6,"contradictionsRejected":2112}. Fields greedyWorse unused and zero, no greedy comparison in this experiment. withinBudget columns 1/2/3 abstract units; rows e=0/1/2/3. naiveGuaranteeLost counts profiles where perfect-answer finite guarantee becomes infinite with one permitted abstention. Max finite extra is conditional on solvable profiles. Question set and costs researcher-selected. No real user, native path, external evidence, full dedup, independent acceptance or unique recent handoff verification. No production modification, training, merge, deployment or additional cost.
