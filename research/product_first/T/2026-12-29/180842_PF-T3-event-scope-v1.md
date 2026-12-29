# PF-T3-event-scope-v1
v3.3. Original synthetic mechanism, no external or private data. Prior blob f122532465cce083a84708d81bd12efa96bbb99b read; T HEAD 3c1f1a6ede5ac0ed8b5aa37a43078a6dc6c6fd36; main 5c72340f11930af54949be4b593030b5d42c6e51; candidate 9b2695b698ad9a7ce69807cc0fb28f29a41bf28c. ID search empty (index limitation), path 404.
Frozen independent expected vectors: initial [4,3], correction [5,3], replay [5,3], wrong period [4,3], withdrawal [null,3], stale target [5,3]. One active observation per period, ordered authorized events assumed. Actual JS 6/6. Latest scalar baseline loses period identity; wrong period and stale target produce 5 and 6 respectively.
```js
const cases=[
{e:[["a","W1",4],["b","W2",3]],want:[4,3]},
{e:[["a","W1",4],["b","W2",3],["c","W1",5,"a"]],want:[5,3]},
{e:[["a","W1",4],["b","W2",3],["c","W1",5,"a"],["c","W1",5,"a"]],want:[5,3]},
{e:[["a","W1",4],["b","W2",3],["c","W2",5,"a"]],want:[4,3]},
{e:[["a","W1",4],["b","W2",3],["c","W1",null,"a"]],want:[null,3]},
{e:[["a","W1",4],["b","W2",3],["c","W1",5,"a"],["d","W1",6,"a"]],want:[5,3]}];
function run(es){let seen=new Set(),active=new Map();for(const [id,w,v,target] of es){if(seen.has(id))continue;seen.add(id);if(target&&active.get(w)?.id!==target)continue;if(!target&&active.has(w))continue;active.set(w,{id,v});}return ["W1","W2"].map(w=>active.get(w)?.v??null)}
for(const {e,want} of cases){const actual=run(e);console.log(actual);if(JSON.stringify(actual)!==JSON.stringify(want))throw Error("mismatch")}
```
N: event_id, period_id, revision_target. M: active_observation_by_scope, invalidate dependent metrics only in changed scope. PF-R monthly payment, PF-P weekly progress, PF-F feedback withdrawal. UI: 这次更正对应上周，本周记录保持不变。 Stale or wrong scope must surface rejection in production; prototype only preserves state. Same ID different payload, out-of-order events, authorization, multi-observation periods, transitive dependencies not verified. No real user evidence or native evaluation. Next T4 opportunity cost and preference threshold; backup conflicting duplicate payload. NOT_ADMITTED; fee 0; quota UNKNOWN.