# PF-T2-revision-scope-v1
2026-12-28 UTC. Original synthetic derivation authorized for this research archive. Input: public design cases v1, blob d3c0e2c566be7be7fa7b2200244a0bf22702e919, main 5c72340f11930af54949be4b593030b5d42c6e51. Frozen candidate 9b2695b698ad9a7ce69807cc0fb28f29a41bf28c exists; PR current head not checked. Prior T head 16423d6044bbbdeef973da9fe24986b0fb7ed10f. Public search did not match repository; connector succeeded.
## New result
PF-P1 baseline capacity 10, mandatory 3, optional 9. Explicit capacity revision to 8 gives shortfall 4; explicit mandatory revision to 2 gives shortfall 1; ambiguous revision must retain UNKNOWN and original ledger. These are synthetic development extensions, not independent holdout. Ask “你改的是本周可用时间，还是必须完成的任务时间？” only if scope unresolved. No automatic cancellation or write. PF-R1 analogous balance versus obligation revision; PF-F1 actual observation versus future target revision. N: revision_scope, target_id, effective_period. M: conditional_shortfall, unresolved_scope, ledger_write=false.
## Executed JS reproduction
```js
const expected=[false,true,true,false];
const caps=[[2,6],[3,5],[4,4],[3,4]];
const actual=caps.map(([a,b])=>a>=3&&a+b>=8);
const oracle=caps.map(([a,b])=>Array.from({length:6},(_,x)=>x).some(x=>3+x<=a&&5-x<=b));
const revisions=[{scope:"capacity",value:8},{scope:"mandatory",value:2},{scope:"unknown",value:8}];
const outputs=revisions.map(r=>r.scope==="unknown"?null:Math.max(0,(r.scope==="mandatory"?r.value:3)+9-(r.scope==="capacity"?r.value:10)));
console.log(actual,oracle,outputs);
if(actual.some((v,i)=>v!==expected[i]||v!==oracle[i])||outputs.some((v,i)=>v!==[4,1,null][i]))throw Error("mismatch");
```
Observed deadline legacy 4/4 (independent integer allocation oracle); new revision arithmetic 3/3, expected by hand before execution. Contiguous slot legacy not executed. Scope labels supplied, not native language recognition. Unknown scope is null in prototype. No empirical loss or preference estimates. No C/D increment. No complete historical deduplication. Next: conflicting revisions with explicit temporal scope; fallback joint conditional feasible region. NOT_ADMITTED; zero new fees; quota UNKNOWN. No production changes, training, Codex, merge or deployment.
