# PF-T2-retraction-v1
2026-12-29 UTC 02:11:57. v3.3. NOT_ADMITTED. Original synthetic extensions to public design cases, no private data. Source blob d3c0e2c566be7be7fa7b2200244a0bf22702e919. Main 5c72340f11930af54949be4b593030b5d42c6e51; frozen CG11 9b2695b698ad9a7ce69807cc0fb28f29a41bf28c; prior T HEAD 16e068a4609818e5aa011d9035ec077e294520e9.
Independent arithmetic reference fixed before execution: cash shortfalls 100,0,100 for original/revised/retracted revision; time shortfalls 2,4,2; feedback time delta -2, outcome unknown after retraction, time delta unchanged -2. Actual JS output matched 9/9.
```js
const expected=[100,0,100,2,4,2,-2,null,-2];
const calc=(cap,items)=>Math.max(0,items.reduce((a,b)=>a+b,0)-cap);
const actual=[calc(1000,[300,450,350]),calc(1000,[300,450,250]),calc(1000,[300,450,350]),calc(10,[3,4,5]),calc(8,[3,4,5]),calc(10,[3,4,5]),4-6,null,4-6];
if(!actual.every((x,i)=>x===expected[i]))throw Error("mismatch");
console.log(actual);
```
Consumer contract: N supplies explicit target revision ID and scope; M invalidates dependent results and recomputes from remaining authorized evidence. Retraction of a correction restores prior value only if still valid; retraction of the sole observation yields UNKNOWN, not zero. PF-R1: refund excluded, PF-P1: mandatory 3 hours preserved, PF-F1: observed time remains independent of outcome. UI: “已撤回这次修改，按之前确认的条件重新计算。” If no surviving evidence: “这项数据已撤回，目前无法计算。” No automatic ledger write. Arithmetic mechanism only; no actual event store, dependency graph, native, holdout, device or real-life validation. History dedup incomplete. Next: conflicting revisions with no valid predecessor; backup feedback dependency invalidation. New fees 0; quota UNKNOWN. No training, Codex, production edits, merge or deployment.
