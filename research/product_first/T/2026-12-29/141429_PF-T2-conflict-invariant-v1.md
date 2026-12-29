# PF-T2-conflict-invariant-v1
Original synthetic public research, v3.3, 2026-12-29. Input PF-R1/P1/F1 public blob d3c0e2c566be7be7fa7b2200244a0bf22702e919; main 5c72340f11930af54949be4b593030b5d42c6e51; CG11 9b2695b698ad9a7ce69807cc0fb28f29a41bf28c; prior T HEAD 96af5f451b384f460b40d526b294ad8b8f476b05. Prior frontier report read back, no rerun. ID commit search empty (index not exhaustive), path 404.
Compare last-write-wins with unresolved alternative values; explicit authoritative correction is singleton, unordered conflict is set. No actual ledger writes. Invariant status across possible worlds may be retained, exact amount only if equal; feedback exact observation unknown when alternatives differ. Independent arithmetic: R gap max(0, tool-250), P gap max(0,12-capacity), F difference observed-6. Initial run 3/6: two R expected last values erroneously omitted 100; F status implementation wrongly conflated known type with known value. Corrected reference and implementation below, development rerun only, not frozen evaluation. Actual 6/6: [{"a":["FEASIBLE",0,0],"last":["FEASIBLE",0],"pass":true},{"a":["UNKNOWN",0,150],"last":["INSUFFICIENT",150],"pass":true},{"a":["INSUFFICIENT",150,200],"last":["INSUFFICIENT",200],"pass":true},{"a":["UNKNOWN",0,4],"last":["FEASIBLE",0],"pass":true},{"a":["INSUFFICIENT",3,4],"last":["INSUFFICIENT",3],"pass":true},{"a":["UNKNOWN",-3,-1],"last":["KNOWN",-1],"pass":true}]
```js
const cases=[
["R",[250],["FEASIBLE",0,0],["FEASIBLE",0]],
["R",[250,400],["UNKNOWN",0,150],["INSUFFICIENT",150]],
["R",[400,450],["INSUFFICIENT",150,200],["INSUFFICIENT",200]],
["P",[8,12],["UNKNOWN",0,4],["FEASIBLE",0]],
["P",[8,9],["INSUFFICIENT",3,4],["INSUFFICIENT",3]],
["F",[3,5],["UNKNOWN",-3,-1],["KNOWN",-1]]
];
function calc(d,v){const n=d==="R"?Math.max(0,300+450+v-1000):d==="P"?Math.max(0,3+4+5-v):v-6;return [d==="F"?"KNOWN":n?"INSUFFICIENT":"FEASIBLE",n]}
const out=cases.map(([d,vs,e,l])=>{const rows=vs.map(v=>calc(d,v));const lo=Math.min(...rows.map(r=>r[1])),hi=Math.max(...rows.map(r=>r[1]));const status=rows.every(r=>r[0]===rows[0][0])&&(d!=="F"||lo===hi)?rows[0][0]:"UNKNOWN";const a=[status,lo,hi];return {a,last:rows.at(-1),pass:JSON.stringify(a)===JSON.stringify(e)&&JSON.stringify(rows.at(-1))===JSON.stringify(l)}});console.log(JSON.stringify(out));if(!out.every(r=>r.pass))throw Error("mismatch");
```
N interface revision_target, authority, alternative_values; M interface invariant_status, result_range, invalidated_dependencies. T: ask only if conflict changes decision or requested exact quantity. R UI: 工具价格有250和400两种记录，前者预算够，后者差150元。请确认价格。 P: 两个时间记录都不足，差3至4小时。 F: 实际投入记录冲突，学习效果仍未知。 Explicit correction must supersede old value; do not retain stale conclusion. Alternatives must be exhaustive and jointly consistent; correlated multi-field conflicts require joint worlds, not Cartesian assumptions. Unknown scope/authority requires clarification. No probability, no user cost measurement, no native or holdout or device or real effect. NOT_ADMITTED, fee 0, quota UNKNOWN. Next T3 prediction/observation/counterfactual isolation; backup joint revision dependency proof.
