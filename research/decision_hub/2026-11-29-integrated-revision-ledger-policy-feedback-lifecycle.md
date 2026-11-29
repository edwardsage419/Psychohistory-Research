# Integrated revision, ledger, policy and feedback lifecycle
2026-11-29. Baseline d0e5afe899daec8220ea08e4fbfccf381f2ef75d; open PRs #63/#62/#61/#60/#59/#54/#52/#51/#50/#49. PR63 confirmed open draft, connector mergeable=false; actual head not returned in nested fields in this read. Existing governance v3.2 7cee2ec8e740ef3b89c0b5d4b2fc7336fac19b85 and sync 26c4d946e48f01858fb8e8c2cb06e4f7ba91bf05 inspected, existing index 812cd70402cb74d9554ee7385fc1107da1d3ca54 and delta 0cbf6f02f6d7999e171fa3f85217ce2258313048 checked. Search for unique handoff returned no results. Prior 12 Nov29 reports listed by compare; this is a cross-module composition candidate, not a new general method or native implementation.
Model: externally supplied complete support over two bits (gain type, mandatory requirement), fixed past investment in type0, initial cash net of past investment and any reflected shared fee; one paid information debit, two hypothetical answer sources, contradictory answer, successive withdrawals, actual receipt, separate research permission withdrawal, correction replacing actual receipt. Source flags and current observation qualification are synthetic host inputs. Two remaining work slots, same first action in all worlds, observed type known at second, requirement may be inferred by qualified support; actions specialized or universal for mandatory A and optional B. Fee shared once. Hard reserve after every debit; optional vector and worst-case remaining cash Pareto front, empty frontier on nonempty support means no guaranteed mandatory plan, not universal impossibility. Conflict has distinct status. Reference uses cumulative bill per world and compatible path join; shares Pareto reduction. No probabilities. Actual observation independent of gain worlds by construction. One fixed forecast pair only supplies a loss diagnostic, not training or scientific acceptance; research permission independent of bookkeeping permission by assumption. Synthetic receipt gate compares current revision, scope, frontier, diagnostic and NONE authority; no real authentication, transaction, transport, persistence or access control. No raw natural language parsing, user, external source, native execution, independent holdout or device performance. Repeated developer configurations, not independent samples. Researcher selected parameters, event order and goals. No production admission/change, training, merge, deployment or added cost.
```js
function lifecycle(){
 const W=[[0,0],[0,1],[1,0],[1,1]],o={grids:0,histories:0,states:0,referenceMatches:0,conflict:0,noMandatoryPlan:0,mandatoryFeasible:0,optionalGuaranteed:0,staleReceiptRejected:0,validReceiptAccepted:0,withdrawalExpands:0,withdrawalLosesGuarantee:0,researchRevokeLedgerUnchanged:0,correctionLedgerChanged:0,weakRefundFalsePass:0,frontierPoints:0};
 const assert=(v,m)=>{if(!v)throw Error(m)};
 function front(vs){let xs=[...new Set(vs.map(x=>x.join(",")))].map(x=>x.split(",").map(Number));return xs.filter(x=>!xs.some(y=>y[0]>=x[0]&&y[1]>=x[1]&&(y[0]>x[0]||y[1]>x[1]))).sort((a,b)=>a[0]-b[0]||a[1]-b[1]);}
 // A requires matching specialist or universal; B optional. Already paid shared
 // entry fee is reflected in the opening snapshot. Two future work slots.
 function runPath(p,w,seq){
  let [t,q]=W[w],cash=p.cash,done=0,paid=p.paid;if(cash<p.reserve)return null;
  for(let day=0;day<2;day++){
   if(day===1&&t===p.invest)cash+=p.gain;
   let x=seq[day];if(!x)continue;
   if(x===4){if(done&2)return null;cash-=p.optional;done|=2;}
   else{if(done&1||x!==q+1&&x!==3)return null;cash-=[0,p.a,p.b,p.a+p.b][x];done|=1;}
   if(!paid){cash-=p.fee;paid=true;}
   if(cash<p.reserve)return null;
  }
  return done&1?[+(!!(done&2)),cash]:null;
 }
 function solve(p){
  if(!p.mask)return [];
  let vals=[],ids=[0,1,2,3].filter(i=>p.mask>>i&1);
  for(let first=0;first<5;first++)for(let z0=0;z0<5;z0++)for(let z1=0;z1<5;z1++){
   let pts=ids.map(i=>runPath(p,i,[first,W[i][0]?z1:z0]));
   if(pts.every(Boolean))vals.push([Math.min(...pts.map(x=>x[0])),Math.min(...pts.map(x=>x[1]))]);
  }return front(vals);
 }
 // Different arithmetic: cumulative unique obligations; enumerate local paths,
 // join by common pre-disclosure action and later observed type.
 function reference(p){
  if(!p.mask)return [];
  let ids=[0,1,2,3].filter(i=>p.mask>>i&1);
  let opts=ids.map(i=>{let [t,q]=W[i],rows=[];
   for(let n=0;n<25;n++){let seq=[n%5,Math.floor(n/5)],usedA=0,usedB=0,bill=0,ok=p.cash>=p.reserve,bal=p.cash;
    for(let d=0;d<2;d++){let x=seq[d];if(x===4){if(usedB++)ok=false;bill+=p.optional;}
     else if(x){if(usedA++||![q+1,3].includes(x))ok=false;bill+=x===3?p.a+p.b:x===1?p.a:p.b;}
     let total=bill+(!p.paid&&(usedA||usedB)?p.fee:0);
     bal=p.cash+(d===1&&t===p.invest?p.gain:0)-total;if(bal<p.reserve)ok=false;
    }if(ok&&usedA===1)rows.push({seq,point:[usedB,bal]});
   }return rows;});
  let points=[];
  function join(i,prior){if(i===ids.length){points.push([Math.min(...prior.map(x=>x.point[0])),Math.min(...prior.map(x=>x.point[1]))]);return;}
   for(let x of opts[i])if(prior.every((y,j)=>x.seq[0]===y.seq[0]&&(W[ids[i]][0]!==W[ids[j]][0]||x.seq[1]===y.seq[1])))join(i+1,prior.concat([x]));
  }join(0,[]);return front(points);
 }
 for(let root of [6,9,15])for(let c=0;c<=5;c++)for(let reserve=0;reserve<=1;reserve++)for(let a=1;a<=2;a++)for(let b=1;b<=2;b++)for(let gain=0;gain<=2;gain++)for(let paid of [false,true]){
  o.grids++;if(c-1<reserve)continue;
  const events=[
   ["debit",1],["sourceA",0],["sourceB",1],["withdrawB"],["withdrawA"],
   ["observe",1],["revokeResearch"],["correctObservation",2]
  ];
  let state={debit:0,answerA:null,answerB:null,obs:0,observed:false,research:true},previous=null;o.histories++;
  function project(s){let mask=root;for(let val of [s.answerA,s.answerB])if(val!==null)W.forEach((w,i)=>{if(w[1]!==val)mask&=~(1<<i)});
   return {mask,cash:c-s.debit+s.obs,reserve,a,b,gain,paid,invest:0,fee:1,optional:1};
  }
  for(let i=0;i<events.length;i++){
   let [e,v]=events[i];if(e==="debit")state.debit=v;
   if(e==="sourceA")state.answerA=v;if(e==="sourceB")state.answerB=v;
   if(e==="withdrawB")state.answerB=null;if(e==="withdrawA")state.answerA=null;
   if(e==="observe"||e==="correctObservation"){state.obs=v;state.observed=true;}
   if(e==="revokeResearch")state.research=false;
   let p=project(state),f=solve(p),ref=reference(p);assert(JSON.stringify(f)===JSON.stringify(ref),"frontier");
   o.states++;o.referenceMatches++;o.frontierPoints+=f.length;
   if(!p.mask)o.conflict++;else if(!f.length)o.noMandatoryPlan++;else{o.mandatoryFeasible++;o.optionalGuaranteed+=+f.some(x=>x[0]===1);}
   // Paired diagnostic only, not candidate admission; forecast versions fixed.
   let feedback=state.observed&&state.research?{baselineLoss:Math.abs(state.obs-1),candidateLoss:Math.abs(state.obs-2)}:null;
   let receipt={revision:i,scope:JSON.stringify([root,state,p]),frontier:f,feedback,authority:"NONE"};
   const accepts=(x)=>x.revision===i&&x.scope===receipt.scope&&JSON.stringify(x.frontier)===JSON.stringify(f)&&JSON.stringify(x.feedback)===JSON.stringify(feedback)&&x.authority==="NONE";
   assert(accepts(receipt),"current receipt");o.validReceiptAccepted++;
   if(previous){assert(!accepts(previous.receipt),"stale receipt");o.staleReceiptRejected++;
    if(p.mask&~previous.p.mask){o.withdrawalExpands++;o.withdrawalLosesGuarantee+=+(previous.f.length>0&&!f.length);}
    if(e==="revokeResearch"){assert(p.cash===previous.p.cash&&JSON.stringify(f)===JSON.stringify(previous.f)&&feedback===null&&previous.receipt.feedback!==null,"purpose isolation");o.researchRevokeLedgerUnchanged++;}
    if(e==="correctObservation"){assert(p.cash===previous.p.cash+1,"correction replaces");o.correctionLedgerChanged++;}
   }
   if(e==="withdrawA"&&p.mask&&f.length===0&&solve({...p,cash:p.cash+1}).length)o.weakRefundFalsePass++;
   previous={receipt,p,f};
  }
 }
 return o;
}
console.log(lifecycle())
```
Actual output {"grids":864,"histories":648,"states":5184,"referenceMatches":5184,"conflict":648,"noMandatoryPlan":1766,"mandatoryFeasible":2770,"optionalGuaranteed":1810,"staleReceiptRejected":4536,"validReceiptAccepted":5184,"withdrawalExpands":1296,"withdrawalLosesGuarantee":121,"researchRevokeLedgerUnchanged":648,"correctionLedgerChanged":648,"weakRefundFalsePass":141,"frontierPoints":4580}. Next step map integration interfaces onto current native candidate and produce a consolidated acceptance proposal rather than multiplying isolated synthetic tests. Unique handoff and repository-wide dedup remain unverified.