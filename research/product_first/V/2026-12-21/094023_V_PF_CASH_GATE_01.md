# V_PF_CASH_GATE_01 v0.1
2026-12-21 UTC. NOT_ADMITTED. Public original synthetic diagnostic, not holdout. Contract main blob 84e3beea7c4dfcfc0ca07314a6aea06d68be5de6; main and V branch prewrite HEAD 5c72340f11930af54949be4b593030b5d42c6e51; CG11 branch HEAD 9b2695b698ad9a7ce69807cc0fb28f29a41bf28c. Source decision_conversation.py blob f56d8dbe0e6430327823549a96b5b4e32152fc3b lines 3142–3188: record_cash_event requires confirmed True, local cash ledger and ACTUAL kind; tracked schedule may pause or recompute. Static evidence only; ACTUAL definition and full feasibility path not checked. Native checkout absent in inspected runtime; API/CLI/web NOT_RUN. Private isolated holdout NOT_OBTAINED.
Frozen expectations: answer if authorized, currency known and sufficient cash; ask if currency missing; reject unauthorized or insufficient cash. Required fields: balance, existing commitments, cost, refund amount and actual receipt, currency, authority. Integer same-currency units, no timing or FX inference. Expected values hand-calculated before execution. Public reference https://docs.python.org/3/library/decimal.html (accessed 2026-12-21), exact money arithmetic; no external data copied.
Executed JS:
```js
const cases=[
["R1",100,0,80,0,true,"CNY",true,"answer",20],
["R2",100,0,120,50,false,"CNY",true,"reject",-20],
["R3",100,0,120,50,true,"CNY",true,"answer",30],
["R4",100,0,80,0,true,null,true,"ask",null],
["P1",100,60,60,0,true,"CNY",true,"reject",-20],
["P2",100,40,60,0,true,"CNY",true,"answer",0],
["F1",100,0,120,50,false,"CNY",false,"reject",null],
["F2",100,0,120,50,true,"CNY",true,"answer",30]];
const calc=(c,mutant=false)=>{let [id,b,held,cost,refund,received,currency,auth]=c;if(!auth)return ["reject",null];if(!currency)return ["ask",null];let remaining=b-held-cost+(received||mutant?refund:0);return [remaining>=0?"answer":"reject",remaining]};
let results=cases.map(c=>({id:c[0],expected:c.slice(8),strict:calc(c),mutant:calc(c,true)}));console.log(results);console.log({strict:results.filter(x=>JSON.stringify(x.expected)===JSON.stringify(x.strict)).length,mutant:results.filter(x=>JSON.stringify(x.expected)===JSON.stringify(x.mutant)).length})
```
Actual strict 8/8, mutant 7/8; R2 false allow, +30 instead of -20. Answer 4, ask 1, reject 3. No claim of product coverage or independent unseen performance. PF-R available cash, PF-P shared commitments, PF-F confirmed receipt/authority; interface input fields above, output status and remaining or null. No actual feedback persistence tested. Next: trace ACTUAL and dated ledger computation, then revision invalidation across plans. Backup: exact time capacity overlap reference. Real data, native, device, real-life effects NOT_RUN. Added paid cost 0, quota unknown.