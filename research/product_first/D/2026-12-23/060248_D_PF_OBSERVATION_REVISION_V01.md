# D_PF_OBSERVATION_REVISION_V01
v3.3; original synthetic mechanism, NOT_ADMITTED. Fixed CG11 9b2695b698ad9a7ce69807cc0fb28f29a41bf28c. Main 5c72340f11930af54949be4b593030b5d42c6e51. Explicit purpose dependency only; withdrawal preserves UNKNOWN. Expected cases fixed before execution: work/45, UNKNOWN/30, study/45, study/30, shopping/30. Actual 5/5. Independent reference is explicit expected labels, not independent holdout. No real records. PF-R: recompute linked expense; PF-P: update task duration; PF-F: preserve missing purpose. No new fee; usage unknown. Next: dependency graph incremental vs full recompute, including edge changes. No production changes. Reproduce with Node:
```js
const cases=[["work",45,"work",45],[null,30,"UNKNOWN",30],["study",45,"study",45],["study",30,"study",30],["shopping",30,"shopping",30]];
const derive=(purpose,minutes)=>({purpose:purpose??"UNKNOWN",minutes});
for(const [p,m,e,n] of cases) console.log(JSON.stringify(derive(p,m))===JSON.stringify({purpose:e,minutes:n}));
```
Limit: only direct dependency projection, no graph traversal, source conflicts or real-world validation. Original synthetic material only.