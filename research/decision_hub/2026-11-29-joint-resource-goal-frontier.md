# Joint resource and goal coverage frontier: bounded exact candidate

Date: 2026-11-29. Manual research, synthetic only. Starting main d6af022370b511167aa18c0b6cc0259f73b3380a, v3.2 blob 7cee2ec8e740ef3b89c0b5d4b2fc7336fac19b85. Read current sync policy, v3.2, preceding cross-plan-factor-dependency-replan study, recent 25 commit summaries and 17 open PR summaries. Draft PR65 report blob f1806cccede8d97673490bc013f8eeff941abeaf; no native execution in this study. Searches for handoff, separator and exact preceding title returned empty, so unique handoff and exhaustive deduplication remain unverified. Continue the preceding factor decomposition with an additive resource/goal coverage subcase, without altering Codex cognition development. No external dataset, no third-party runtime inference, no training or added expense.

## Contract and proof

Four independent prospective plan groups, each with a choice of skip or one of two execution modes; nonnegative integer cash/time costs in synthetic units, and goal coverage encoded by bits. Each complete choice has vector (c,t,m), where costs sum and m is bitwise OR. Query asks whether there exists a joint choice satisfying c<=B, t<=H and (m&G)==G. No probability or cardinal personal utility. A partial row can be discarded when a retained row with the SAME goal mask has both costs no greater. Every common suffix adds identical resource costs and ORs identical goal bits, preserving dominance. Induction over groups proves preservation of existential feasibility for every upper cap and goal inclusion query. One concrete witness is retained with each row. This does not preserve every feasible action, identity preference, option-specific counterfactual, number of feasible choices, or arbitrary objective. Costs with timing, shared identity prerequisites, dependence, exclusive goals or nonlinear interactions require an enriched state or full joint model; unknown facts and constraints cannot be deemed absent. Cache reusable for cap/goal queries only if option vectors and state semantics remain fixed. Structural or evidence changes require revision and requalification. Publication and consent remain native host responsibilities.

Reference independently enumerates all 3^4 choices, without pruning. Weak comparator separately minimizes cash and time among goal-qualified complete choices, allowing minima from different witnesses. It is an intentionally weak comparator, not a measured production bug.

## Executed results

81 researcher-selected cost grids, three required goal masks, cash and time caps 1..10: 24,300 queries. 11,166 feasible. Every frontier classification agrees with direct enumeration; all 11,166 returned witnesses independently reconstructed and checked. Weak comparator: 2,349 false passes and 0 false rejections. Total final rows 6,561 full versus 1,481 compressed (77.43% reduction); maximum compressed rows per model 26. DP transition candidates 8,883 (includes intermediate stages); full reference generation 6,561 final combinations, so do not claim construction faster. Full query row-count upper bound 1,968,300 versus compressed 444,300, not measured operations, latency, or RSS; actual comparison can short-circuit. Dominance filtering itself has cost. Frontier size can be exponential.

First false pass: all four grid values 1, required mask 3, caps cash 2 and time 1. Min cash=2, min time=1; corresponding qualified frontier contains (cash,time,mask)=(4,1,3),(2,8,3),(5,5,7),(8,2,7),(3,12,7). No row meets both caps. Do not publish a witness manufactured by joining independent minima.

## Reproducer

Run with a standard JavaScript runtime (Node); executed here using JavaScript tool. The fixed grid is a public synthetic development experiment, not independent holdout.

```js
function experiment(){
 const stats={models:0,queries:0,feasible:0,weakFalsePass:0,weakFalseReject:0,fullRows:0,frontierRows:0,peakFrontier:0,dpTransitions:0,referenceRowsScanned:0,frontierRowsScanned:0,firstFalse:null};
 const covered=(s,g)=>(s&g)===g;
 const prune=rows=>{const groups=new Map();for(const row of rows){const [c,t,m]=row;let g=groups.get(m)||[];if(g.some(x=>x[0]<=c&&x[1]<=t))continue;g=g.filter(x=>!(c<=x[0]&&t<=x[1]));g.push(row);groups.set(m,g)}return [...groups.values()].flat()};
 for(let k=0;k<81;k++){const p=Array.from({length:4},(_,i)=>Math.floor(k/3**i)%3+1);
 const options=p.map((v,i)=>[[0,0,0],[v,4,1<<(i%3)],[4,v,(1<<(i%3))|(i===3?2:0)]]);
 let frontier=[[0,0,0,[]]];
 for(const opts of options){const rows=[];for(const [c,t,m,w] of frontier)for(let j=0;j<3;j++){const [dc,dt,dm]=opts[j];rows.push([c+dc,t+dt,m|dm,[...w,j]])}stats.dpTransitions+=rows.length;frontier=prune(rows);stats.peakFrontier=Math.max(stats.peakFrontier,frontier.length)}
 const all=[];for(let n=0;n<81;n++){const w=Array.from({length:4},(_,i)=>Math.floor(n/3**i)%3);let c=0,t=0,m=0;for(let i=0;i<4;i++){c+=options[i][w[i]][0];t+=options[i][w[i]][1];m|=options[i][w[i]][2]}all.push([c,t,m,w])}
 stats.models++;stats.fullRows+=all.length;stats.frontierRows+=frontier.length;
 for(const g of [3,5,7])for(let b=1;b<=10;b++)for(let h=1;h<=10;h++){stats.queries++;
 const ref=all.filter(x=>covered(x[2],g));const expected=ref.some(x=>x[0]<=b&&x[1]<=h);
 const found=frontier.find(x=>covered(x[2],g)&&x[0]<=b&&x[1]<=h);
 stats.referenceRowsScanned+=all.length;stats.frontierRowsScanned+=frontier.length;
 if(Boolean(found)!==expected)throw Error("classification");
 if(found){stats.feasible++;let c=0,t=0,m=0;for(let i=0;i<4;i++){const a=options[i][found[3][i]];c+=a[0];t+=a[1];m|=a[2]}if(c!==found[0]||t!==found[1]||m!==found[2]||c>b||t>h||!covered(m,g))throw Error("witness")}
 const weak=ref.length>0&&Math.min(...ref.map(x=>x[0]))<=b&&Math.min(...ref.map(x=>x[1]))<=h;
 if(weak&&!expected){stats.weakFalsePass++;if(!stats.firstFalse)stats.firstFalse={p,g,b,h,minCash:Math.min(...ref.map(x=>x[0])),minHours:Math.min(...ref.map(x=>x[1])),qualifiedFrontier:frontier.filter(x=>covered(x[2],g))}}
 if(!weak&&expected)stats.weakFalseReject++;
 }}
 return stats
}
console.log(JSON.stringify(experiment(),null,2));
```

## Next responsibility and boundaries

Manual research candidate: combine time-window and commitment-state constraints, preserve witnesses under cross-plan factor revisions. Codex may integrate only within authorized later scope; preserve versioned method registry and host-level qualification. Independent acceptance must retain unseen scenarios, assess true native routes, and compare equivalent tasks and budgets; no independent performance, product capability, scientific method admission or competitor superiority claim here. No production modifications, merge, deployment or changes to frozen records.
