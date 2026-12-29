# PF-T5-robust-frontier-v1
v3.3; 2026-12-29 UTC. Original synthetic derivation, owner-authorized public research; source public case PF-P1 blob d3c0e2c566be7be7fa7b2200244a0bf22702e919. Main 5c72340f11930af54949be4b593030b5d42c6e51; CG11 9b2695b698ad9a7ce69807cc0fb28f29a41bf28c; T prior HEAD 925caa8d0c5bd831d6c85ba9a74ac4821ddf808a. Commit search for ID empty, target 404; search indexing not exhaustive.
Input: capacity 10, mandatory 3, goals 4 and 5. Synthetic losses 2(4-x),2(5-y). Integer feasible count independently 30 minus 3 = 27; continuous lower bound max loss >= half sum >=2, equality only x=3,y=4. Endpoint (2,5) loss 4. Interaction costs assumed perfect understanding and response; compare min(2,h,c,d); unknown actual costs remain UNKNOWN. No probabilities. 
Actual JS executed, expected frozen before calculation [27,2,"3,4",2,0,4], output identical 6/6.
```js
const expected=[27,2,"3,4",2,0,4];
let rows=[];
for(let x=0;x<=4;x++)for(let y=0;y<=5;y++)if(x+y<=7)rows.push([x,y,Math.max(2*(4-x),2*(5-y))]);
let m=Math.min(...rows.map(r=>r[2]));
let best=rows.filter(r=>r[2]===m);
const actual=[rows.length,m,best.map(r=>r.slice(0,2).join(",")).join(";"),Math.min(2,3,4,5),Math.min(2,0,4,5),Math.max(2*(4-2),2*(5-5))];
if(!actual.every((v,i)=>v===expected[i]))throw Error("mismatch");
console.log(actual);
```
N: adjustable_targets, unknown_preferences; M: feasible_frontier, minimax_loss, interaction_cost. PF-R: search feasible alternatives before asking; PF-P: offer conditional 3/4 split; PF-F: preserve observed effort separately from unknown outcomes. UI: 本周还差2小时。若两项目标同等重要，可以安排编程3小时、英语4小时。 No write or action without permission. Counterexample: indivisible tasks or asymmetric losses invalidate threshold; conditional display may incur decision errors, so h alone is insufficient outside ideal assumptions. Evidence independent synthetic mechanism only, no native, holdout, device, real-life validation. NOT_ADMITTED; fee 0; quota UNKNOWN. Next T2 conflicting revisions and dependency invalidation, backup T3 observation separation.
