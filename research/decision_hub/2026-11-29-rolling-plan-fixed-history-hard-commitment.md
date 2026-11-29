# Rolling replan with observed prefix and hard commitment
2026-11-29. Baseline ee092965dcad66e86657d55486be55ef80f9be75. Companion executed-prefix-shared-obligation-goal-frontier and earlier joint goal deadline / obligation union reports. New narrow contribution: condition feasible continuation on actual executed action, observed income at cutoff, and one retained hard commitment, while exposing an optional two-goal frontier. No novel general algorithm or corpus-wide dedup claim.
## Contract
Three days, one slot/day. Goals A/B share a one-time fee; C independent. Each goal has its own payment, once-only action and deadline. Day-one action is fixed actual history (wait/A/B/C), validated against initial balance and reserve; nonnegative observed income at start of day 2 is included in current cash. It is independent of day-one action by construction. Remaining decisions only days 2/3; A is a confirmed mandatory goal, already completed or must meet deadline. B/C are optional; frontier of attainable completion bits after preserving A, no arbitrary preference or choice. No qualifying source or actual real ledger, every field supplied by synthetic host. Project state from fixed prefix then enumerate suffix. Reference independently enumerates full three-day paths conditioned on same first action and cumulative union of bills; compare entire set of completion masks as well as mandatory-filtered frontier. An invalid historical prefix is excluded, not repaired or declared feasible. No future income uncertainty in this second experiment. Baselines (1) ignore hard A; (2) allow changing first action retroactively with same initial budget and observed income; deliberately invalid prospective alternatives. falsePass means empty valid frontier becomes nonempty; overstates means valid frontier nonempty but weak frontier contains an unattainable optional vector. No claim of actual product defects. Optional tradeoff means two incomparable vectors. A's mandatory status is a user-supplied constraint, not assigned by product. No cancellation, prediction or training.
```js
function experiment(){
const o={inputCases:0,validHistories:0,invalidHistory:0,frontierMatches:0,mandatoryInfeasible:0,optionalTradeoff:0,dropCommitmentFalsePass:0,rewriteHistoryFalsePass:0,dropCommitmentOverstates:0,rewriteHistoryOverstates:0,frontierPoints:0};
const front=xs=>[...new Set(xs)].filter(x=>!xs.some(y=>y!==x&&(x&y)===x)).sort((x,y)=>x-y);
const eq=(x,y)=>String(x)===String(y);
function state(p,first){
 if(p.c<p.r)return null;
 let c=p.c,done=0,paid=false;
 if(first){let f=first!==3;c-=p.cost[first-1]+(f?p.fee:0);if(c<p.r)return null;done=1<<(first-1);paid=f;}
 return {c:c+p.h,done,paid};
}
function advance(p,s,t,a){
 if(!a)return s;
 let bit=1<<(a-1),shared=a!==3;
 if(s.done&bit||t>p.dead[a-1])return null;
 let c=s.c-p.cost[a-1]-(shared&&!s.paid?p.fee:0);
 if(c<p.r)return null;
 return {c,done:s.done|bit,paid:s.paid||shared};
}
function suffix(p,s){
 let all=[];
 for(let a=0;a<4;a++)for(let b=0;b<4;b++){
  let v=advance(p,s,2,a);if(v){let z=advance(p,v,3,b);if(z)all.push(z.done);}
 }return all;
}
// Independent reference: full history via cumulative obligations, conditioned
// on the actual first action. No reuse of the projected-state transition.
function oracle(p,first){
 let rows=[];
 for(let n=0;n<64;n++){
  let seq=[n%4,(n>>2)&3,(n>>4)&3];if(seq[0]!==first)continue;
  let done=new Set(),ok=p.c>=p.r;
  for(let t=1;t<=3;t++){
   let a=seq[t-1];if(a){if(done.has(a)||t>p.dead[a-1])ok=false;done.add(a);}
   let bill=[...done].reduce((s,z)=>s+p.cost[z-1],0)+(done.has(1)||done.has(2)?p.fee:0);
   if(p.c+(t>=2?p.h:0)-bill<p.r)ok=false;
  }
  if(ok)rows.push([...done].reduce((s,z)=>s|(1<<(z-1)),0));
 }
 return rows;
}
const projection=rows=>front(rows.filter(x=>x&1).map(x=>x>>1));
const covers=(f,x)=>f.some(v=>(v&x)===x);
for(let c=0;c<=6;c++)for(let r=0;r<=1;r++)for(let a=1;a<=2;a++)for(let b=1;b<=2;b++)for(let d=1;d<=2;d++)for(let fee=1;fee<=2;fee++)for(let h=0;h<=2;h++)for(let da=2;da<=3;da++)for(let db=2;db<=3;db++){
 const p={c,r,cost:[a,b,d],fee,h,dead:[da,db,3]};
 const all=[0,1,2,3].map(first=>{let s=state(p,first);return s?suffix(p,s):[]});
 const rewritten=projection(all.flat());
 for(let first=0;first<4;first++){
  o.inputCases++;
  let s=state(p,first),ref=oracle(p,first);
  if(!s){o.invalidHistory++;if(ref.length)throw Error("invalid prefix");continue;}
  o.validHistories++;
  let f=projection(all[first]),v=projection(ref);
  if(!eq(f,v)||!eq([...new Set(all[first])].sort(),[...new Set(ref)].sort()))throw Error("reference mismatch");
  o.frontierMatches++;o.frontierPoints+=f.length;o.mandatoryInfeasible+=+(!f.length);
  o.optionalTradeoff+=+(f.length===2);
  let dropped=front(all[first].map(x=>x>>1));
  o.dropCommitmentFalsePass+=+(!f.length&&dropped.length>0);
  o.rewriteHistoryFalsePass+=+(!f.length&&rewritten.length>0);
  o.dropCommitmentOverstates+=+(f.length>0&&dropped.some(x=>!covers(f,x)));
  o.rewriteHistoryOverstates+=+(f.length>0&&rewritten.some(x=>!covers(f,x)));
 }
}
return o;
}
console.log(experiment())
```
Actual output {"inputCases":10752,"validHistories":7104,"invalidHistory":3648,"frontierMatches":7104,"mandatoryInfeasible":1792,"optionalTradeoff":1208,"dropCommitmentFalsePass":1792,"rewriteHistoryFalsePass":704,"dropCommitmentOverstates":2708,"rewriteHistoryOverstates":1732,"frontierPoints":6520}. Synthetic grid and model chosen by researcher; overlaps prior work, same author and shared frontier reduction, not independent acceptance. No native route, persistence, real user, external evidence, device resource measurement, unique handoff verification or repository-wide dedup. No production change, training, PR merge, deployment or additional cost.