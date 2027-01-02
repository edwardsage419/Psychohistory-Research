# N_SCOPE_LEX 2027-01-02 NOT_ADMITTED
原创合成开发诊断；来源 PF58/PF62 at 118440d70fa80a8fc208eae07e3d23f5c6fc28cd，CG13 b1cad245356b0ef8f345d64af32a8336071e3b0a。旧入口为模拟词汇拒绝和受限语法，非原生复跑。凭据拒绝由PF62作者断言支持；旧模型对据的全局拒绝仅为近似。无未来入账情景，NO_CONFIRMED_ROUTE不等于现实无解。自由改写仍失败。JS UTF16跨度；事实、目标、动作、前置、资源可供PF-P适配，主体固定第一人称，未知与修订未接通。语法未覆盖所有否定；不得生产放行。原生及DecisionState NOT_RUN。原创底稿授权项目归档。
```js
function parse(s,legacy=false){
 const state={goals:[],facts:[],actions:[],resources:{},evidence:[],unknown:[]};
 for(const m of s.matchAll(/[^，。；]+/gu)){
 const c=m[0];let x,role;
 if(legacy&&/据/.test(c))return null;
 if(/^(?:不|没|别|未|朋友)/.test(c))return null;
 if(x=c.match(/^我想拿到(.+)$/)){state.goals=x[1].split(/和|、/);role="goal"}
 else if(x=c.match(/^我已有(.+)$/)){if(/未|不|没|可能|大概|或者/.test(x[1]))return null;state.facts=x[1].split(/和|、/);role="fact"}
 else if(x=c.match(/^(预算|可用)(\d+)(元|分钟)$/)){if(state.resources[x[3]]!==undefined)return null;state.resources[x[3]]=+x[2];role="resource"}
 else if(!legacy&&(x=c.match(/^我只有(一小时|\d+分钟)和(\d+)块$/))){state.resources["分钟"]=x[1]==="一小时"?60:parseInt(x[1]);state.resources["元"]=+x[2];role="resource"}
 else if(x=c.match(/^(?:有了(.+?)才能)?(.+?)花(\d+)元用(\d+)分钟得到(.+)$/)){
 if([x[1]||"",x[2],x[5]].some(v=>/不|没|未|可能|或者|大概|朋友|他|她/.test(v)))return null;
 state.actions.push({pre:x[1]?[x[1]]:[],id:x[2],cost:+x[3],time:+x[4],out:x[5]});role="action"}
 else return null;
 state.evidence.push([role,m.index,m.index+c.length,c]);
 }
 if(!state.goals.length||!state.actions.length||state.actions.length>6||new Set(state.actions.map(a=>a.id)).size!==state.actions.length||!Number.isInteger(state.resources["元"])||!Number.isInteger(state.resources["分钟"]))return null;
 return state;
}
function solve(s,legacy=false){
 const q=parse(s,legacy);if(!q)return "REVIEW";
 if(!q.evidence.every(([r,i,j,c])=>s.slice(i,j)===c))throw Error("span");
 const walk=(have,used,y,t)=>q.goals.every(g=>have.has(g))||q.actions.some(a=>!used.has(a.id)&&a.pre.every(v=>have.has(v))&&a.cost<=y&&a.time<=t&&walk(new Set([...have,a.out]),new Set([...used,a.id]),y-a.cost,t-a.time));
 return walk(new Set(q.facts),new Set(),q.resources["元"],q.resources["分钟"])?"READY":"NO_CONFIRMED_ROUTE";
}
const sample="我想拿到书和讲义，预算260元，可用60分钟，购书花280元用10分钟得到书，报名花20元用10分钟得到凭证，有了凭证才能领材料花30元用20分钟得到讲义";
const free="我只有一小时和80块，海报跟展签能共用一次排版吗？排版半小时20块，印海报20分钟40块，做展签10分钟20块。";
const cases=[
 [sample,"NO_CONFIRMED_ROUTE"],[sample.replaceAll("凭证","凭据"),"NO_CONFIRMED_ROUTE"],[free,"REVIEW"],
 ["我想拿到样本，我只有一小时和80块，有了收据才能领取花20元用30分钟得到样本，我已有收据","READY"],
 ["我想拿到样本，预算80元，可用60分钟，有了收据才能领取花20元用30分钟得到样本","NO_CONFIRMED_ROUTE"],
 ["我想拿到样本，预算80元，可用60分钟，有了收据才能领取花20元用30分钟得到样本，我已有未核实收据","REVIEW"],
 ["我想拿到样本，预算80元，可用60分钟，不能领取花20元用30分钟得到样本","REVIEW"],
 ["我想拿到样本，预算80元，可用60分钟，领取花20元用30分钟得到样本，我已有可能无效的收据","REVIEW"]
];
console.log(JSON.stringify(cases.map(([s,w])=>({s,w,old:solve(s,true),actual:solve(s)})),null,2));
```
实测：
```json
[
  {
    "s": "我想拿到书和讲义，预算260元，可用60分钟，购书花280元用10分钟得到书，报名花20元用10分钟得到凭证，有了凭证才能领材料花30元用20分钟得到讲义",
    "w": "NO_CONFIRMED_ROUTE",
    "old": "NO_CONFIRMED_ROUTE",
    "actual": "NO_CONFIRMED_ROUTE"
  },
  {
    "s": "我想拿到书和讲义，预算260元，可用60分钟，购书花280元用10分钟得到书，报名花20元用10分钟得到凭据，有了凭据才能领材料花30元用20分钟得到讲义",
    "w": "NO_CONFIRMED_ROUTE",
    "old": "REVIEW",
    "actual": "NO_CONFIRMED_ROUTE"
  },
  {
    "s": "我只有一小时和80块，海报跟展签能共用一次排版吗？排版半小时20块，印海报20分钟40块，做展签10分钟20块。",
    "w": "REVIEW",
    "old": "REVIEW",
    "actual": "REVIEW"
  },
  {
    "s": "我想拿到样本，我只有一小时和80块，有了收据才能领取花20元用30分钟得到样本，我已有收据",
    "w": "READY",
    "old": "REVIEW",
    "actual": "READY"
  },
  {
    "s": "我想拿到样本，预算80元，可用60分钟，有了收据才能领取花20元用30分钟得到样本",
    "w": "NO_CONFIRMED_ROUTE",
    "old": "REVIEW",
    "actual": "NO_CONFIRMED_ROUTE"
  },
  {
    "s": "我想拿到样本，预算80元，可用60分钟，有了收据才能领取花20元用30分钟得到样本，我已有未核实收据",
    "w": "REVIEW",
    "old": "REVIEW",
    "actual": "REVIEW"
  },
  {
    "s": "我想拿到样本，预算80元，可用60分钟，不能领取花20元用30分钟得到样本",
    "w": "REVIEW",
    "old": "REVIEW",
    "actual": "REVIEW"
  },
  {
    "s": "我想拿到样本，预算80元，可用60分钟，领取花20元用30分钟得到样本，我已有可能无效的收据",
    "w": "REVIEW",
    "old": "REVIEW",
    "actual": "REVIEW"
  }
]
```
下一项：未知前置最少追问及真实DecisionState接口。