# Qualified parameter to conditional policy bridge
2026-11-29. Research candidate; synthetic development; native and independent NOT_RUN; authority NONE.
Baseline f1bafdafe3dc1ba7003e18b97feef54623fb1540; open PRs #63/#62/#61/#60/#59/#54/#52/#51. Read V08_ENGINE blob 6e0cbce22236b0f9d3b7f82e7217936959e2892c, V08_RESEARCH_INTEGRATION dc1cd0973bf138e076530935b0317bac63c4d86e, V08_INDEPENDENT_HANDOFF b0a70c4634693a916febc82ecddd39031b33bd33 at candidate 734686980b19da9291bdd08b67d4e2519c011acf. Compared earlier knowledge bridge df5a962a58ba0601b6014fad47c39cd3ebdb0e33, ledger integration cf792bd6aba79bc3edd2d9329084362604c4c63a and unified contract a3bec6480cf122fca90755b81cf12004619ad52a. New contribution: explicit tri-state policy outcome under missing qualified per-world fees, with independently expressed finite completion reference; prior synthetic planning and scope checks reused in concept. No claim of corpus-wide dedup.
## Model
Synthetic raw Chinese text with Unicode scalar spans, four host-confirmed parameters: current cash, reserve, investment, contingent future gain. This is a generated candidate fixture, NOT language parsing. Gain only after investment in period 2, not opening cash. Two possible future needs, fees a/b; universal cost a+b. Both possible worlds remain in domain. Disclosure controls whether world-specific actions can differ. Costs nonnegative integers; unqualified fees unknown, no fallback to superseded source. Synthetic current day 5. For each policy, FAIL if structural or known lower-bound resource violation; PASS only if all required fees qualified and affordable; UNKNOWN otherwise. Aggregate: PASS if any guaranteed policy, FAIL if every policy fails, otherwise UNKNOWN. Partial results do not authorize action. Missing costs unbounded above, reference truncates at cash+gain+1 because any fee at or above that cap necessarily violates resource constraints. No probabilities. Reference enumerates completions and evaluates each fixed policy, not clairvoyant choice. Same-value source version check is a simple identity inequality, not actual receipt publication. Raw projection uses host-confirmed field equality, not independent recognition; fixed generated spans and one-field perturbations. Expired/revoked/wrong-world/unconfirmed/missing/future/wrong-unit modes synthetic; no external retrieval, actual source license or public-data authenticity validation. No full scope, revision/grant transaction, persistent checkpoint or native code execution in this batch. No independent test set or real user outcomes. Researcher selected parameter grid; overlaps prior studies.
## Actual JS execution
```js
function run(){
 const modes=["valid","expired","revoked","wrong_world","unconfirmed","missing","future","wrong_unit","same_value_new_version"];
 const cases=[["valid","valid"],...modes.slice(1).flatMap(m=>[[m,"valid"],["valid",m]]),["missing","missing"],["expired","revoked"]];
 const stats={configs:0,requests:0,policies:0,pass:0,fail:0,unknown:0,weakZeroUnsupported:0,weakZeroContradicted:0,weakOldUnsupported:0,weakOldContradicted:0,semanticReject:0,sameValueOldReceiptReject:0,referenceCompletions:0,partialDefiniteFail:0,partialDefinitePass:0};
 const assert=(x,m)=>{if(!x)throw Error(m)};
 const roles=["cash","reserve","investment","future_gain"];
 function rawInput(vals){
  let raw="🧭",claims=[];
  const phrases=["现有","至少保留","先投入","第二期可能到账"];
  for(let i=0;i<4;i++){raw+=phrases[i];let start=Array.from(raw).length;raw+=String(vals[i]);let end=Array.from(raw).length;raw+="元。";claims.push({role:roles[i],start,end,value:vals[i],unit:"CNY",period:i===3?2:0,kind:i===3?"scenario":"confirmed",subject:"self"});}
  return {raw,claims};
 }
 function project(raw,claims,confirmed){
  if(claims.length!==4||new Set(claims.map(x=>x.role)).size!==4)return null;
  let out={};
  for(let x of claims){
   let i=roles.indexOf(x.role);
   if(i<0||!Number.isSafeInteger(x.value)||x.value<0||x.unit!=="CNY"||x.subject!=="self"||x.period!==(i===3?2:0)||x.kind!==(i===3?"scenario":"confirmed")||Array.from(raw).slice(x.start,x.end).join("")!==String(x.value)||JSON.stringify(x)!==JSON.stringify(confirmed[i]))return null;
   out[x.role]=x.value;
  }return out;
 }
 function source(world,value,mode){
  let old={id:world+":1",world,unit:"CNY",period:2,purpose:"decision",observed:1,expires:8,confirmed:true,revoked:false,value:1};
  let latest={...old,id:world+":2",value,observed:4,expires:8};
  if(mode==="expired")latest.expires=4;
  if(mode==="revoked")latest.revoked=true;
  if(mode==="wrong_world")latest.world=1-world;
  if(mode==="unconfirmed")latest.confirmed=false;
  if(mode==="missing")latest=null;
  if(mode==="future")latest.observed=6;
  if(mode==="wrong_unit")latest.unit="USD";
  if(mode==="same_value_new_version")old.value=value;
  return {old,latest};
 }
 function qualify(s,w){
  let x=s.latest;
  return x&&x.world===w&&x.unit==="CNY"&&x.period===2&&x.purpose==="decision"&&x.observed<=5&&5<=x.expires&&x.confirmed&&!x.revoked?x.value:null;
 }
 function policy(p,fees,j,x,y,reveal){
  let avail=p.cash-p.investment*j+p.future_gain*j-p.reserve;
  if(p.cash-p.investment*j<p.reserve||x===1||y===0||(!reveal&&x!==y))return "FAIL";
  let needed=new Set(x===2||y===2?[0,1]:[0,1]); // both worlds require a fee, universal uses both
  let low=0,unknown=false;
  for(let z of [x,y]){
   let ids=z===2?[0,1]:[z];
   let bound=ids.reduce((s,i)=>s+(fees[i]??0),0);
   low=Math.max(low,bound);unknown ||= ids.some(i=>fees[i]===null);
  }
  return low>avail?"FAIL":unknown?"UNKNOWN":"PASS";
 }
 function reference(p,fees,j,x,y,reveal){
  if(p.cash-p.investment*j<p.reserve||![0,2].includes(x)||![1,2].includes(y)||(!reveal&&x!==y))return "FAIL";
  const cap=p.cash+p.future_gain+1;
  const d=fees.map(f=>f===null?Array.from({length:cap+1},(_,i)=>i):[f]);
  let yes=0,n=0;
  for(let a of d[0])for(let b of d[1]){
   let cost=[a,b,a+b],balance=p.cash-p.investment*j+p.future_gain*j;
   yes+=+(balance-cost[x]>=p.reserve&&balance-cost[y]>=p.reserve);n++;
  }
  stats.referenceCompletions+=n;
  return yes===n?"PASS":yes===0?"FAIL":"UNKNOWN";
 }
 const aggregate=a=>a.includes("PASS")?"PASS":a.every(x=>x==="FAIL")?"FAIL":"UNKNOWN";
 for(let c=0;c<=5;c++)for(let reserve=0;reserve<=1;reserve++)for(let k=1;k<=2;k++)for(let g=0;g<=2;g++)for(let a=1;a<=2;a++)for(let b=1;b<=2;b++)for(let reveal of [false,true]){
  stats.configs++;
  let {raw,claims}=rawInput([c,reserve,k,g]);let p=project(raw,claims,claims);assert(p,"projection");
  for(let field of ["start","role","value","unit","period","kind","subject"]){
   let bad=claims.map(x=>({...x}));let x=bad[0];x[field]=typeof x[field]==="number"?x[field]+1:x[field]+"!";
   assert(project(raw,bad,claims)===null,"semantic");stats.semanticReject++;
  }
  for(let [m,n] of cases){
   let ss=[source(0,a,m),source(1,b,n)],fees=ss.map(qualify),strong=[],zero=[],old=[];
   for(let j of [0,1])for(let x=0;x<3;x++)for(let y=0;y<3;y++){
    let result=policy(p,fees,j,x,y,reveal);assert(result===reference(p,fees,j,x,y,reveal),"policy mismatch");strong.push(result);
    zero.push(policy(p,fees.map(f=>f??0),j,x,y,reveal));
    old.push(policy(p,fees.map((f,i)=>f??ss[i].old.value),j,x,y,reveal));
    stats.policies++;
   }
   let z=aggregate(strong),w=aggregate(zero),o=aggregate(old);
   stats.requests++;stats[z.toLowerCase()]++;
   stats.weakZeroUnsupported+=+(w==="PASS"&&z==="UNKNOWN");stats.weakZeroContradicted+=+(w==="PASS"&&z==="FAIL");
   stats.weakOldUnsupported+=+(o==="PASS"&&z==="UNKNOWN");stats.weakOldContradicted+=+(o==="PASS"&&z==="FAIL");
   if(fees.includes(null)){stats.partialDefiniteFail+=+(z==="FAIL");stats.partialDefinitePass+=+(z==="PASS");}
   if(m==="same_value_new_version"||n==="same_value_new_version"){
    let prior=ss.map(s=>s.old.id).join("|"),current=ss.map(s=>s.latest?.id??"MISSING").join("|");
    assert(prior!==current,"receipt identity");stats.sameValueOldReceiptReject++;
   }
  }
 }
 return stats;
}
console.log(run())
```
Observed: {"configs":576,"requests":10944,"policies":196992,"pass":942,"fail":3458,"unknown":6544,"weakZeroUnsupported":6544,"weakZeroContradicted":0,"weakOldUnsupported":5656,"weakOldContradicted":0,"semanticReject":4032,"sameValueOldReceiptReject":1152,"referenceCompletions":378040,"partialDefiniteFail":2672,"partialDefinitePass":0}.
Weak baselines that substitute zero or old fee report unsupported PASS if strong UNKNOWN and contradicted PASS if strong FAIL. Unsupported is not proven factually infeasible. Count requests repeated across source modes, not independent people or tasks. Next interface: confirmed obligation projection -> qualified current fee per world with identity/status -> scoped conditional policy adapter -> verified result receipt. Candidate registry remains NOT_ADMITTED; existing C028 and authority boundaries unchanged. Unique recent product handoff and full repository dedup not verified. No production change, training, merge, deployment or additional cost.
