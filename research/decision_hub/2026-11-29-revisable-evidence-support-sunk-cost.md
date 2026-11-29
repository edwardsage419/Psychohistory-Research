# Revisable evidence support and sunk information costs
2026-11-29. Baseline 225c247e36d2d94dd8a824fc1386afbd8297d498; open PRs 63/62/61/60/59/54/52/51 checked. Read cross-revision-computation-reuse-publication d8c272ad337e99afd0159385d9eccb38983a76db, cash-cost-information-policy-frontier fe2e4018f6d1d6d1f9325fef1f9e959e6547c329, qualified-parameter-conditional-policy-bridge e4def64bd4fb4fe01ed1737626ac50c64796d20e. Reuse existing four-world model. New narrow contribution: revision of qualified answers can widen previously narrowed support while paid information cost remains sunk. No general novelty or full dedup claim.
## Contract
Immutable qualified base support root; latest event per source, no fallback to superseded versions. Source A answers gain type, B requirement type. Current eligible answers restrict support; revoke or ineligible latest removes that source's restriction. Conflict means empty support, never vacuous pass. No automatic correction of a contradictory base; conflict needs explicit review. Paid information is one actual debit in synthetic ledger, acquired only if reserve allows; later eligibility loss is not a refund. Real refund requires separately observed event. Repeated source A events are hypothetical revisions of same purchased information, B is free. Initial investment and later required action as earlier model; t observed before later action, q not disclosed unless inferable. PASS common feasible policy; FAIL all individual worlds infeasible; OPEN otherwise; conflict separately; cash below reserve separately. No investment actually executed; all calculations prospective. Reference reconstructs each prefix by reverse latest source lookup and independent per-world action-pair enumeration. Weak baselines monotone intersection across revisions and hypothetical refund upon ineligible latest A. A receipt identity comparison is illustrative only, not actual authentication, client, publication, or concurrency. Same-value latest answer changes identity, not numeric status.
## Actual JS
```js
function experiment(){
 const W=[[0,0],[0,1],[1,0],[1,1]];
 const out={grids:0,histories:0,states:0,pass:0,fail:0,open:0,conflict:0,unaffordable:0,supportExpands:0,staleNarrowingPass:0,refundedFeePass:0,sameValueRevision:0,staleReceiptReject:0,oracleChecks:0};
 const assert=(x,m)=>{if(!x)throw Error(m)};
 function solve(mask,c,k,g,a,b,r){
  if(!mask)return "CONFLICT";
  if(c<r)return "UNAFFORDABLE";
  const S=W.filter((_,i)=>mask>>i&1);
  const fit=(j,t,q,univ)=>c-(j?k:0)>=r&&c-(j?k:0)+(j===t+1?g:0)-(univ?a+b:[a,b][q])>=r;
  if([0,1,2].some(j=>S.every(([t,q])=>fit(j,t,q,S.some(([T,Q])=>T===t&&Q!==q)))))return "PASS";
  if(S.every(([t,q])=>![0,1,2].some(j=>fit(j,t,q,false))))return "FAIL";
  return "OPEN";
 }
 function oracle(mask,c,k,g,a,b,r){
  if(!mask)return "CONFLICT";if(c<r)return "UNAFFORDABLE";
  let ids=[0,1,2,3].filter(i=>mask>>i&1);
  const opts=ids.map(i=>{const [t,q]=W[i];let choices=[];for(let j=0;j<3;j++)for(let z of [q,2]){
   let money=c;if(j)money-=k;if(money<r)continue;if(j===t+1)money+=g;money-=[a,b,a+b][z];if(money>=r)choices.push([j,z]);
  }return choices});
  if(opts.every(x=>!x.length))return "FAIL";
  function walk(i,prev){if(i===ids.length)return true;return opts[i].some(([j,z])=>prev.every(([J,Z],l)=>j===J&&(W[ids[l]][0]!==W[ids[i]][0]||z===Z))&&walk(i+1,prev.concat([[j,z]])))}
  return walk(0,[])?"PASS":"OPEN";
 }
 for(let root=1;root<16;root++)for(let cash=0;cash<=5;cash++)for(let k=1;k<=2;k++)for(let g=0;g<=2;g++)for(let a=1;a<=2;a++)for(let b=1;b<=2;b++)for(let r=0;r<=1;r++){
  out.grids++;
  // Only acquire paid information if the initial reserve allows the debit.
  if(cash-1<r)continue;
  for(let x of [0,1])for(let y of [0,1]){
   const history=[
    {id:"pay",op:"debit",amount:1},
    {id:"a1",op:"answer",source:"A",dim:0,val:x,eligible:true},
    {id:"b1",op:"answer",source:"B",dim:1,val:y,eligible:true},
    {id:"a2",op:"answer",source:"A",dim:0,val:1-x,eligible:true},
    {id:"b2",op:"revoke",source:"B"},
    {id:"a3",op:"answer",source:"A",dim:0,val:1-x,eligible:false},
    {id:"a4",op:"answer",source:"A",dim:0,val:x,eligible:true},
    {id:"a5",op:"answer",source:"A",dim:0,val:x,eligible:true}
   ];
   const current=new Map();let spent=0,prior=root,weak=root,prevReceipt=null,prevStatus=null;out.histories++;
   for(let i=0;i<history.length;i++){
    const e=history[i];
    if(e.op==="debit")spent+=e.amount;else current.set(e.source,e);
    let support=root;
    for(const event of current.values())if(event.op==="answer"&&event.eligible)W.forEach((w,n)=>{if(w[event.dim]!==event.val)support&=~(1<<n)});
    // Rebuild directly from immutable prefix, selecting last version for each source.
    const prefix=history.slice(0,i+1);let refMask=0;
    for(let n=0;n<4;n++)if(root>>n&1){
     const valid=["A","B"].every(source=>{let event=prefix.slice().reverse().find(z=>z.source===source);return !event||event.op!=="answer"||!event.eligible||W[n][event.dim]===event.val});
     if(valid)refMask|=1<<n;
    }
    let refSpent=prefix.filter(z=>z.op==="debit").reduce((v,z)=>v+z.amount,0);
    assert(support===refMask&&spent===refSpent,"ledger");
    const status=solve(support,cash-spent,k,g,a,b,r);
    assert(status===oracle(refMask,cash-refSpent,k,g,a,b,r),"policy");out.oracleChecks++;
    out.states++;out[status.toLowerCase()]++;
    if(support&~prior)out.supportExpands++;
    // Weak monotone intersection cannot restore previously eliminated worlds.
    weak&=support;
    if(solve(weak,cash-spent,k,g,a,b,r)==="PASS"&&status!=="PASS")out.staleNarrowingPass++;
    // Weak hypothetical refund on revoked or ineligible purchased A answer.
    if(i>=5&&i===5&&solve(support,cash,k,g,a,b,r)==="PASS"&&status!=="PASS")out.refundedFeePass++;
    const receipt=JSON.stringify([root,i,spent,[...current.values()].map(z=>z.id),support]);
    if(prevReceipt!==null){assert(receipt!==prevReceipt,"receipt");out.staleReceiptReject++;}
    if(i===7){assert(prior===support&&prevStatus===status,"same value revision");out.sameValueRevision++;}
    prevReceipt=receipt;prevStatus=status;prior=support;
   }
  }
 }
 return out;
}
console.log(experiment())
```
Observed {"grids":4320,"histories":12960,"states":103680,"pass":46976,"fail":24208,"open":10032,"conflict":22464,"unaffordable":0,"supportExpands":24192,"staleNarrowingPass":0,"refundedFeePass":2880,"sameValueRevision":12960,"staleReceiptReject":90720,"oracleChecks":103680}. Grid overlaps earlier synthetic studies; each history has eight events. staleNarrowingPass counts weak PASS versus any non-PASS, not proven factual loss. refundedFeePass only at ineligible A event. staleReceiptReject is inequality check, not actual rejection by production gateway. No raw language parsing, external evidence, actual user, scientific admission, independent acceptance, device performance, native entry or persistent storage. Researcher chose inputs and revision order. Unique recent handoff not verified. No production modification, training, merge, deployment or additional cost.