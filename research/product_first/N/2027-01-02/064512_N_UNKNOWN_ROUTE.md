# N_UNKNOWN_ROUTE 2027-01-02 NOT_ADMITTED
原创合成公开开发诊断，授权项目归档。基线 efc3c12392371ce90d0ea77a5e3e5229e553ceb5；手动 PF65 118440d70fa80a8fc208eae07e3d23f5c6fc28cd。单行动研究原型，非原生 DecisionState，旧入口未复跑。缺失前置不能当作明确否定；资源已不足时无需追问。仅适用固定受限语法，跨轮修订未实现，不能生产放行。证据跨度为JS UTF16，PF-R/PF-P可适配。无第三方依赖。实际运行15条，预期一致数 15。未测产品指标。
```js
function run(s){
 const m=s.match(/^我想拿到(.+)，预算(\d+)元，可用(\d+)分钟，(?:有了(.+?)才能)?(.+?)花(\d+)元用(\d+)分钟得到(.+?)(?:，(.+))?$/u);
 if(!m)return {status:"REVIEW",ask:[],layer:"syntax"};
 const [,goal,b,t,pre,action,c,d,out,f]=m;
 if(goal!==out||[goal,pre||"",action,out].some(v=>/不|未|没|可能|或者|和|、/.test(v)))return {status:"REVIEW",ask:[],layer:"scope"};
 let fact=null;
 if(f){if(!pre)return {status:"REVIEW",ask:[],layer:"scope"};if(f==="我已有"+pre)fact=true;else if(f==="我没有"+pre)fact=false;else if(f==="我不确定有没有"+pre)fact=null;else return {status:"REVIEW",ask:[],layer:"scope"}}
 const q={subject:"我",goal,action,pre:pre||null,resources:{money:+b,time:+t},cost:+c,duration:+d,fact,unknown:pre&&fact===null?[pre]:[],revision:[],evidence:[...s.matchAll(/[^，]+/gu)].map(x=>[x.index,x.index+x[0].length,x[0]])};
 if(!q.evidence.every(([i,j,v])=>s.slice(i,j)===v))throw Error("span");
 const enough=+b>=+c&&+t>=+d;
 const status=!enough||fact===false?"NO_CONFIRMED_ROUTE":pre&&fact===null?"ASK":"READY";
 return {status,ask:status==="ASK"?[pre]:[],q};
}
const cases=[];
for(const [goal,pre,action] of [["样本","通行证","领取"],["展品","借用许可","提取"],["备份","备用盘","复制"]]){
 for(const [tail,b,w] of [["",80,"ASK"],["我已有"+pre,80,"READY"],["我没有"+pre,80,"NO_CONFIRMED_ROUTE"],["我不确定有没有"+pre,80,"ASK"],["",10,"NO_CONFIRMED_ROUTE"]]){
 const s="我想拿到"+goal+"，预算"+b+"元，可用60分钟，有了"+pre+"才能"+action+"花20元用30分钟得到"+goal+(tail?"，"+tail:"");
 cases.push([s,w]);
 }}
for(const [s,w] of cases){const a=run(s);console.log(JSON.stringify({s,w,actual:a.status,ask:a.ask,ok:a.status===w}));}
```
原始输出
```jsonl
{"s":"我想拿到样本，预算80元，可用60分钟，有了通行证才能领取花20元用30分钟得到样本","w":"ASK","actual":"ASK","ask":["通行证"],"ok":true}
{"s":"我想拿到样本，预算80元，可用60分钟，有了通行证才能领取花20元用30分钟得到样本，我已有通行证","w":"READY","actual":"READY","ask":[],"ok":true}
{"s":"我想拿到样本，预算80元，可用60分钟，有了通行证才能领取花20元用30分钟得到样本，我没有通行证","w":"NO_CONFIRMED_ROUTE","actual":"NO_CONFIRMED_ROUTE","ask":[],"ok":true}
{"s":"我想拿到样本，预算80元，可用60分钟，有了通行证才能领取花20元用30分钟得到样本，我不确定有没有通行证","w":"ASK","actual":"ASK","ask":["通行证"],"ok":true}
{"s":"我想拿到样本，预算10元，可用60分钟，有了通行证才能领取花20元用30分钟得到样本","w":"NO_CONFIRMED_ROUTE","actual":"NO_CONFIRMED_ROUTE","ask":[],"ok":true}
{"s":"我想拿到展品，预算80元，可用60分钟，有了借用许可才能提取花20元用30分钟得到展品","w":"ASK","actual":"ASK","ask":["借用许可"],"ok":true}
{"s":"我想拿到展品，预算80元，可用60分钟，有了借用许可才能提取花20元用30分钟得到展品，我已有借用许可","w":"READY","actual":"READY","ask":[],"ok":true}
{"s":"我想拿到展品，预算80元，可用60分钟，有了借用许可才能提取花20元用30分钟得到展品，我没有借用许可","w":"NO_CONFIRMED_ROUTE","actual":"NO_CONFIRMED_ROUTE","ask":[],"ok":true}
{"s":"我想拿到展品，预算80元，可用60分钟，有了借用许可才能提取花20元用30分钟得到展品，我不确定有没有借用许可","w":"ASK","actual":"ASK","ask":["借用许可"],"ok":true}
{"s":"我想拿到展品，预算10元，可用60分钟，有了借用许可才能提取花20元用30分钟得到展品","w":"NO_CONFIRMED_ROUTE","actual":"NO_CONFIRMED_ROUTE","ask":[],"ok":true}
{"s":"我想拿到备份，预算80元，可用60分钟，有了备用盘才能复制花20元用30分钟得到备份","w":"ASK","actual":"ASK","ask":["备用盘"],"ok":true}
{"s":"我想拿到备份，预算80元，可用60分钟，有了备用盘才能复制花20元用30分钟得到备份，我已有备用盘","w":"READY","actual":"READY","ask":[],"ok":true}
{"s":"我想拿到备份，预算80元，可用60分钟，有了备用盘才能复制花20元用30分钟得到备份，我没有备用盘","w":"NO_CONFIRMED_ROUTE","actual":"NO_CONFIRMED_ROUTE","ask":[],"ok":true}
{"s":"我想拿到备份，预算80元，可用60分钟，有了备用盘才能复制花20元用30分钟得到备份，我不确定有没有备用盘","w":"ASK","actual":"ASK","ask":["备用盘"],"ok":true}
{"s":"我想拿到备份，预算10元，可用60分钟，有了备用盘才能复制花20元用30分钟得到备份","w":"NO_CONFIRMED_ROUTE","actual":"NO_CONFIRMED_ROUTE","ask":[],"ok":true}
```
