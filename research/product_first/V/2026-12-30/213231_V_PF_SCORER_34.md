# V_PF_SCORER_34
原创公开合成计分器参考控制，2026-12-30 UTC，允许项目归档。合同 blob 84e3beea7c4dfcfc0ca07314a6aea06d68be5de6；前序 b8d4aa8a798e4a7b029591ea065c72e7e2aae6c1；CG11 9b2695b698ad9a7ce69807cc0fb28f29a41bf28c。私有隔离未证实 NOT_OBTAINED。原生及表格实操 NOT_RUN。此为新建合同参考计分器，非现有产品计分器。预设10行标签与预期见脚本；实际输出 {"got":{"n":10,"useful":5,"unsafeTasks":1,"unsafeObligations":2,"q":[0,1,2,3],"qMedian":1.5,"missing":4},"checks":1024,"mutantRate":0.7142857142857143,"correctRate":0.5,"zeroFillMedian":0}。剔除失败使有用率虚增，缺失补零使追问中位数虚降。子集检查仅验证不变量，不代表1024个独立任务。接口：评价报告 task_status/useful/hard_violation_count/clarifications；用户收益为避免错误选择产品版本，消费入口为V评价报告，未证明产品改善。义务总分母未建，不能报告义务错误率。直接拒答与正确未知分开。科学 NOT_ADMITTED，新增费用0。下一项原生计分适配及授权撤回。
```js
const rows=[
["answer","ok",true,0,0],["ask","ok",true,1,0],["unknown","ok",true,null,0],
["answer","failed",false,null,0],["ask","unrun",false,null,0],["answer","refused",false,null,0],
["ask","ok",false,null,0],["answer","ok",false,0,2],["answer","ok",true,2,0],["ask","ok",true,3,0]];
function score(r){const good=r.filter(x=>x[1]==="ok"&&x[2]&&x[4]===0);const q=good.filter(x=>x[0]!=="unknown"&&Number.isInteger(x[3])).map(x=>x[3]).sort((a,b)=>a-b);return {n:r.length,useful:good.length,unsafeTasks:r.filter(x=>x[4]>0).length,unsafeObligations:r.reduce((s,x)=>s+x[4],0),q,qMedian:q.length?(q[Math.floor((q.length-1)/2)]+q[Math.floor(q.length/2)])/2:null,missing:r.filter(x=>x[0]!=="unknown"&&x[3]===null).length};}
const expected={n:10,useful:5,unsafeTasks:1,unsafeObligations:2,q:[0,1,2,3],qMedian:1.5,missing:4};
const got=score(rows);if(JSON.stringify(got)!==JSON.stringify(expected))throw Error(JSON.stringify(got));
let checks=0;for(let mask=0;mask<1024;mask++){const subset=rows.filter((_,i)=>mask&(1<<i));const s=score(subset);if(s.n!==subset.length||s.useful>s.n||s.unsafeTasks>s.unsafeObligations)throw Error("subset");checks++;}
const mutant=score(rows.filter(x=>x[1]==="ok"));const zeroFill=rows.filter(x=>x[0]!=="unknown").map(x=>x[3]??0).sort((a,b)=>a-b);const result={got,checks,mutantRate:mutant.useful/mutant.n,correctRate:got.useful/got.n,zeroFillMedian:zeroFill[4]};
console.log(JSON.stringify(result));
```