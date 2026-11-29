# Cash-cost information acquisition and implementable policy value
2026-11-29. Baseline 293c9ed54352a4bbb9c5657414895ef1d0b49971. Companion abstention-bounded-clarification. Same qualified four-world finite support and irreversible investment model as correlated-gain-commitment-clarification. This extension charges hypothetical information costs to the actual resource ledger before investment, checks the cash reserve after every purchase, and optimizes worst-case terminal cash subject to satisfying the required action in every possible world. Unlike preceding abstract query-burden minimization, costs here are in the same synthetic integer monetary unit as cash. No actual purchase or user authorization, no probabilities, no scalar life utility. No recommendation to buy information.
## Contract
At state (support,cash,remaining questions,remaining abstentions), either stop asking and select a robust nonanticipating policy, or acquire one nontrivial binary answer by paying its cost now. Answer branches restrict support; permitted unknown branch retains support, consumes cost and query. Later requirement remains hidden unless inferred, gain type known before second action. A feasible policy must satisfy reserve at every debit and required action in every world. Optimize maximum guaranteed terminal cash; no robust feasible policy = negative infinity. A question is optional; stop can always be chosen if feasible. Compare free information, paid information, paid with at most one unanswered question, and immediate action. A hypothetical truthful answer may require real evidence and cannot be assumed obtainable. The free baseline is intentionally optimistic, not a claim prior work made this error.
Reference independently enumerates action pairs across worlds and compatible decisions, then exhaustively checks threshold feasibility of every available adaptive question strategy. Same researcher and assumptions; not independent acceptance. Integer threshold range includes one above maximal possible cash. Grid 5760 configurations x four profiles, 23040 requests, overlap prior synthetic cases. No external retrieval or actual users. No persistent/native entry; candidate authority NONE; no production admission. Unique product handoff/full dedup not verified. Researcher chose model, costs and objective; real users must confirm objective and costs. No training, merge, deployment or additional expense.
```js
function experiment(){
 const worlds=[[0,0],[0,1],[1,0],[1,1]], masks=[12,10,6], profiles=[[1,1,1],[1,2,1],[2,1,1],[2,2,1]];
 const o={grids:0,requests:0,referenceChecks:0,immediateFeasible:0,freeFeasible:0,paidFeasible:0,freeOnly:0,paidUnlock:0,paidImprovesExisting:0,freeImprovesButPaidDoesNot:0,oneAbstentionLosesPaidGuarantee:0,oneAbstentionPaidFeasible:0,maximumPaidImprovement:0,maximumFreeOverestimate:0};
 for(let root=1;root<16;root++)for(let c=0;c<=5;c++)for(let k=1;k<=2;k++)for(let g=0;g<=3;g++)for(let a=1;a<=2;a++)for(let b=1;b<=2;b++)for(let r=0;r<=1;r++){
  o.grids++;
  function stop(m,C){
   let best=-Infinity;
   for(let j=0;j<3;j++){
    let paid=C-(j?k:0);if(paid<r)continue;
    let low=Infinity;
    for(let i=0;i<4;i++)if(m>>i&1){
     let [t,q]=worlds[i];
     const both=worlds.some(([T,Q],l)=>(m>>l&1)&&t===T&&q!==Q);
     low=Math.min(low,paid+(j===t+1?g:0)-(both?a+b:[a,b][q]));
    }
    if(low>=r)best=Math.max(best,low);
   }
   return best;
  }
  // Independent terminal feasibility test: per-world action-pair enumeration
  // with a common initial action and common later action within observed type.
  function terminal(m,C,target){
   const ids=[0,1,2,3].filter(i=>m>>i&1);
   const opts=ids.map(i=>{
    let [t,q]=worlds[i],out=[];
    for(let j=0;j<3;j++)for(let z of [q,2]){
     let bal=C-(j?k:0);
     if(bal>=r&&bal+(j===t+1?g:0)-[a,b,a+b][z]>=target)out.push([j,z]);
    }return out;
   });
   function walk(i,prev){
    if(i===ids.length)return true;
    return opts[i].some(([j,z])=>prev.every(([J,Z],l)=>j===J&&(worlds[ids[l]][0]!==worlds[ids[i]][0]||z===Z))&&walk(i+1,prev.concat([[j,z]])));
   }return walk(0,[]);
  }
  const initial=stop(root,c);
  for(let costs of profiles){
   const memo=new Map();
   function solve(m,C,avail,e,free){
    let key=[m,C,avail,e,free].join(":");if(memo.has(key))return memo.get(key);
    let best=stop(m,C);
    for(let q=0;q<3;q++)if(avail>>q&1){
     let x=m&masks[q],y=m&~masks[q],D=C-(free?0:costs[q]);
     if(!x||!y||D<r)continue;
     const next=avail&~(1<<q);
     let v=Math.min(solve(x,D,next,e,free),solve(y,D,next,e,free),e?solve(m,D,next,e-1,free):Infinity);
     best=Math.max(best,v);
    }
    memo.set(key,best);return best;
   }
   function ref(m,C,qs,e,target,free){
    if(terminal(m,C,target))return true;
    return qs.some(q=>{
     let x=m&masks[q],y=m&~masks[q],D=C-(free?0:costs[q]);
     if(!x||!y||D<r)return false;
     let rest=qs.filter(i=>i!==q);
     return ref(x,D,rest,e,target,free)&&ref(y,D,rest,e,target,free)&&(!e||ref(m,D,rest,e-1,target,free));
    });
   }
   let f=solve(root,c,7,0,true),p=solve(root,c,7,0,false),e=solve(root,c,7,1,false);
   if(!(f>=p&&p>=initial&&p>=e&&e>=initial))throw Error("monotonicity");
   for(let [value,abst,free] of [[f,0,true],[p,0,false],[e,1,false]]){
    // Integer cash range: threshold feasibility verifies all attainable levels.
    for(let target=r;target<=c+g+1;target++){
     if((value>=target)!==ref(root,c,[0,1,2],abst,target,free))throw Error("reference mismatch");
     o.referenceChecks++;
    }
   }
   o.requests++;o.immediateFeasible+=+Number.isFinite(initial);o.freeFeasible+=+Number.isFinite(f);o.paidFeasible+=+Number.isFinite(p);o.freeOnly+=+(Number.isFinite(f)&&!Number.isFinite(p));o.paidUnlock+=+(!Number.isFinite(initial)&&Number.isFinite(p));o.paidImprovesExisting+=+(Number.isFinite(initial)&&p>initial);o.freeImprovesButPaidDoesNot+=+(Number.isFinite(initial)&&f>initial&&p===initial);o.oneAbstentionLosesPaidGuarantee+=+(Number.isFinite(p)&&!Number.isFinite(e));o.oneAbstentionPaidFeasible+=+Number.isFinite(e);
   if(Number.isFinite(initial)&&Number.isFinite(p))o.maximumPaidImprovement=Math.max(o.maximumPaidImprovement,p-initial);
   if(Number.isFinite(p)&&Number.isFinite(f))o.maximumFreeOverestimate=Math.max(o.maximumFreeOverestimate,f-p);
  }
 }
 return o;
}
console.log(experiment())
```
Observed {"grids":5760,"requests":23040,"referenceChecks":380160,"immediateFeasible":13024,"freeFeasible":15408,"paidFeasible":13400,"freeOnly":2008,"paidUnlock":376,"paidImprovesExisting":1357,"freeImprovesButPaidDoesNot":4915,"oneAbstentionLosesPaidGuarantee":376,"oneAbstentionPaidFeasible":13024,"maximumPaidImprovement":2,"maximumFreeOverestimate":3}. Free-only = feasible with free information but not after actual query cost; paid unlock = not feasible without query but feasible with paid information. Maximum cash differences conditional on finite outcomes. Counts repeated across cost profiles, not independent cases. Abstention bound is hypothetical, not a validated property of users.