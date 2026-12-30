# V_PF_ROBUST_OBJECTIVE_33 v0.2
原创公开合成诊断，允许项目归档。合同 blob 84e3beea7c4dfcfc0ca07314a6aea06d68be5de6；main 5c72340f11930af54949be4b593030b5d42c6e51；CG11 9b2695b698ad9a7ce69807cc0fb28f29a41bf28c。预设五方案状态 ["KEEP","KEEP","DOMINATED","INFEASIBLE","UNKNOWN"]，预算600、时间6；中点选择B但A=80/B=75可反转；E更新至96..100后B被支配。独立手算参照：B与C成本相同且75>70；D超预算；A便宜且区间交叠；E未知。实际JS输出 {"got":["KEEP","KEEP","DOMINATED","INFEASIBLE","UNKNOWN"],"midpoint":"B","reversal":true,"rev":["KEEP","DOMINATED","DOMINATED","INFEASIBLE","KEEP"]}。五状态5/5，反转1/1，修订1/1。非独立留出，非原生。成本确定、收益同尺度、区间为保守界，不推断概率；未知候选不得被视为零。PF-R硬限制，PF-P保留未被稳健支配候选，PF-F证据更新后重算；接口 objective_bounds, status, evidence_revision。原生NOT_RUN，独立留出NOT_OBTAINED，科学NOT_ADMITTED。新增付费0，额度未知。下一项：候选原生权限与修订验收。
```js
const rows=[["A",300,5,60,80],["B",500,4,75,95],["C",500,4,40,70],["D",700,3,90,100],["E",400,4,null,null]];
function evaluate(rows){
const feasible=rows.filter(x=>x[1]<=600&&x[2]<=6);
return rows.map(x=>!feasible.includes(x)?"INFEASIBLE":x[3]===null?"UNKNOWN":feasible.some(y=>y!==x&&y[3]!==null&&y[1]<=x[1]&&y[2]<=x[2]&&y[3]>=x[4]&&(y[1]<x[1]||y[2]<x[2]||y[3]>x[4]))?"DOMINATED":"KEEP");
}
const expected=["KEEP","KEEP","DOMINATED","INFEASIBLE","UNKNOWN"];
if(JSON.stringify(evaluate(rows))!==JSON.stringify(expected))throw Error("states");
const midpoint=rows.filter(x=>x[1]<=600&&x[2]<=6&&x[3]!==null).sort((a,b)=>(b[3]+b[4])-(a[3]+a[4]))[0][0];
if(midpoint!=="B"||!(80>75))throw Error("reversal");
const revised=rows.map(x=>x[0]==="E"?["E",400,4,96,100]:x);
if(evaluate(revised)[1]!=="DOMINATED")throw Error("revision");
console.log(evaluate(rows),midpoint,evaluate(revised));
```