# Executed prefix, shared obligation and joint deadline frontier
2026-11-29. Baseline 90dc6432a4084147f481ad4f235bde0c7b72b1c2; open PRs 63/62/61/60/59/54/52/51 checked. Read cross-decision-obligation-union 19fa2b270056d448bd93b587049198d284c5eecf, joint-goal-deadline-extension-frontier 6587769d44804abed17808e7986368178455fbdf, support-expansion-policy-cache-boundary 553b092fac99f51f7559c3957c8955fd081b935a. Extends their finite model by fixing past action, shared-fee payment state, and conditional future income; not a claim of novel general algorithm or full repository dedup.
## Contract
Current cash is already net of past payments. executed flag fixes past investment, paid flag fixes the shared fee's already-reflected status. Both are qualified synthetic inputs; no actual ledger evidence or past-action validation. Two optional future goals each use one work slot before their hard deadline, with distinct costs and one shared fee once on first goal if outstanding. Three remaining periods, one action per period, initial and post-debit reserve. Two worlds have zero or g future income at start of period 2 if investment executed; both possible, no probability. Same period-1 action in both worlds, then observe world and adapt. Guaranteed completion vector is componentwise minimum of each binary goal's completion across worlds; retain nondominated vectors. If goal A is a confirmed hard commitment, filter for A=1, not an optional tradeoff. Reference separately enumerates base-3 action strings and cumulative unique bills, joins common first action, shares frontier reduction. Baseline false reject: re-charge already reflected fee; baseline false pass: incorrectly credit one synthetic unit for past executed investment (fixed amount in weak comparator, not recovered real cost). One goal individually possible does not imply both jointly possible. clairvoyantOnly zero because the low-income world dominates and any of its paths can be repeated in high-income world; not a general result. policyChecks counts compatible pairs across main and weak baseline solves, not independent cases. No actual user, raw language, source qualification, native runtime, independent acceptance or device measurement. Researcher selected parameters, overlapping earlier grids; no automatic cancellation or execution.
```js
function experiment(){
 const o={configs:0,policyChecks:0,jointPass:0,separatePassJointFail:0,clairvoyantOnly:0,doubleDebitFalseReject:0,recreditFalsePass:0,oldCommitmentLost:0,frontierPoints:0,referenceMismatch:0};
 const eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
 const front=vs=>[...new Set(vs.map(v=>v.join(",")))].map(v=>v.split(",").map(Number)).filter((v,i,all)=>!all.some(w=>w.every((z,j)=>z>=v[j])&&w.some((z,j)=>z>v[j]))).sort((a,b)=>a[0]-b[0]||a[1]-b[1]);
 function paths(p,world){
   let out=[];
   function rec(t,c,done,paid,actions){
    if(t===4){out.push({actions,point:[+(done&1?1:0),+(done&2?1:0)]});return}
    if(t===2&&p.executed)c+=world*p.g;
    for(let x=0;x<3;x++){
     if(x&&(done&(1<<(x-1))||t>p.dead[x-1]))continue;
     const debit=x?p.cost[x-1]+(paid?0:p.fee):0;
     if(c-debit<p.reserve)continue;
     rec(t+1,c-debit,done|(x?1<<(x-1):0),paid||!!x,actions.concat(x));
    }
   }
   if(p.cash>=p.reserve)rec(1,p.cash,0,p.paid,[]);
   return out;
 }
 function solve(p){
   let L=paths(p,0),R=paths(p,1),points=[];
   for(let l of L)for(let r of R)if(l.actions[0]===r.actions[0]){
     points.push(l.point.map((v,i)=>Math.min(v,r.point[i])));o.policyChecks++;
   }
   return {f:front(points),L,R};
 }
 function oracle(p){
   let sets=[];
   for(let w=0;w<2;w++){
    let map=[[],[],[]];
    for(let n=0;n<27;n++){
     let seq=[n%3,Math.floor(n/3)%3,Math.floor(n/9)],ok=p.cash>=p.reserve,used=new Set();
     for(let t=1;t<=3;t++){
      let x=seq[t-1];
      if(x&&(used.has(x)||t>p.dead[x-1]))ok=false;
      if(x)used.add(x);
      let bill=[...used].reduce((s,z)=>s+p.cost[z-1],0)+(!p.paid&&used.size?p.fee:0);
      if(p.cash+(t>=2&&p.executed?w*p.g:0)-bill<p.reserve)ok=false;
     }
     if(ok)map[seq[0]].push([+used.has(1),+used.has(2)]);
    }
    sets.push(map);
   }
   let all=[];for(let x=0;x<3;x++)for(let l of sets[0][x])for(let r of sets[1][x])all.push([Math.min(l[0],r[0]),Math.min(l[1],r[1])]);
   return front(all);
 }
 const both=f=>f.some(v=>v[0]===1&&v[1]===1);
 for(let cash=0;cash<=6;cash++)for(let reserve=0;reserve<=1;reserve++)for(let a=1;a<=2;a++)for(let b=1;b<=2;b++)for(let fee=1;fee<=2;fee++)for(let paid of [false,true])for(let executed of [false,true])for(let g=0;g<=2;g++)for(let da=1;da<=3;da++)for(let db=1;db<=3;db++){
  let p={cash,reserve,cost:[a,b],fee,paid,executed,g,dead:[da,db]},s=solve(p);
  if(!eq(s.f,oracle(p)))throw Error("frontier mismatch");o.configs++;o.frontierPoints+=s.f.length;
  let ok=both(s.f);o.jointPass+=+ok;
  o.separatePassJointFail+=+(!ok&&s.f.some(v=>v[0])&&s.f.some(v=>v[1]));
  o.clairvoyantOnly+=+(!ok&&[s.L,s.R].every(v=>v.some(x=>x.point[0]&&x.point[1])));
  if(paid){const weak=both(solve({...p,paid:false}).f);o.doubleDebitFalseReject+=+(ok&&!weak);}
  if(executed){const weak=both(solve({...p,cash:cash+1}).f);o.recreditFalsePass+=+(!ok&&weak);}
  o.oldCommitmentLost+=+(!s.f.some(v=>v[0])&&s.f.some(v=>v[1]));
 }
 return o;
}
console.log(experiment())
```
Actual execution repeated before archive: {"configs":12096,"policyChecks":318572,"jointPass":4224,"separatePassJointFail":2688,"clairvoyantOnly":0,"doubleDebitFalseReject":1152,"recreditFalsePass":768,"oldCommitmentLost":432,"frontierPoints":13920,"referenceMismatch":0}. Unique recent handoff and full dedup remain unverified. No production modification, training, PR merge, deployment or additional cost.