# Historical reference meaning and explicit carry-forward across revisions
2026-11-29. Baseline 57e3756d09ea9c2442840ccd8bafc32274414bc6; companion scoped-reference-conditional-projection. Fixed v0.8 candidate 734686980b19da9291bdd08b67d4e2519c011acf from same turn. Builds on earlier cross-revision receipt invalidation, adds a narrow migration contract for historical referents and relative dates. Not a general NLU or authorization implementation.
## Contract
A confirmed synthetic rule preserves original resolved entity incarnation and calendar month, not mutable label, display position or "本月" re-evaluated against a later turn. Original fixture month 2026-11, calendar rolls to 2026-12. Host explicitly approves carry-forward in these fixtures, with unchanged session instance and grant, active exact entity incarnations and available exact historical month keys. Approval is a Boolean test fixture, not actual user consent. It does not establish actual evidence eligibility, period relevance, or authority to recommend a future action based on an expired historical requirement. Real host must separately distinguish historical proposition from currently applicable obligation and validate evidence, ongoing purpose and effective time. Month availability here means retained admissible input in fixture, not a real freshness assertion. If a rule is intended to recur, requires explicit recurrence semantics and a different migration. Replaced entity has new incarnation A#2, no alias assumed. New receipt always bound to current revision, historical rule id and original keys; old receipt rejected. Actual native host migration not executed.
Reference event eligibility independently enumerates effects of each event (reorder, month roll, removal, replacement, month unavailability, grant/instance change, denied migration, unrelated revision). Point-world comparison exact predicate evaluation on all integer combinations 0..3 across union of original and weak re-resolved keys. Weak comparator reinterprets original words using new context, even if historical meaning remains. It is hypothetical, not observed product defect. Weak wrong counts include UNKNOWN, false PASS/FAIL, and INACTIVE vs PASS. Original rule truth does not imply overall decision feasibility. Point sets synthetic, no probabilities. Blanket invalidation counter simply counts all eligible explicitly approved migrations, not demonstrated user time saving. Same researcher and assumptions, overlapping cases, no independent acceptance. No full repository dedup, real data, native ledger, language understanding beyond fixed references, actual privacy/authorization or device test. No production modification, training, merge, deployment or extra cost.
```js
function study(){
 const O={histories:0,transitionChecks:0,carryEligible:0,carryBlocked:0,freshReceiptChecks:0,oldReceiptRejected:0,pointChecks:0,weakRebindingWrong:0,weakRebindingUnsafePass:0,weakRebindingFalseFail:0,weakRebindingOther:0,blanketInvalidationLosesSupportedContinuation:0,explicitMigrationDenied:0};
 const S=x=>JSON.stringify(x),eq=(a,b)=>S(a)===S(b),assert=(x,m)=>{if(!x)throw Error(m)};
 const original={instance:"s1",rev:1,grant:"g1",order:["A#1","B#1"],entities:["A#1","B#1"],months:["2026-11","2026-12"],current:"2026-11",next:"2026-12"};
 const key=(id,month)=>[id,month,"budget","CNY"];
 const refs=["甲","乙","前者","后者"],times=["本月","下月"];
 const id=(name,ctx)=>name==="甲"?ctx.entities.find(s=>s.startsWith("A#")):name==="乙"?ctx.entities.find(s=>s.startsWith("B#")):ctx.order[name==="前者"?0:1];
 const date=(time,ctx)=>time==="本月"?ctx.current:ctx.next;
 function newKeys(mentions,ctx){return mentions.map(([r,t])=>key(id(r,ctx),date(t,ctx)));}
 function currentReceipt(saved,ctx,approved){
  // Historical confirmation is immutable. This hypothetical host approves
  // carrying it forward for the exact original quantity identities only.
  if(!approved||ctx.instance!==saved.instance||ctx.grant!==saved.grant||saved.keys.some(k=>!ctx.entities.includes(k[0])||!ctx.months.includes(k[1])))return null;
  return {instance:ctx.instance,revision:ctx.rev,grant:ctx.grant,keys:saved.keys.map(k=>k.slice()),historical:saved.id,authority:"NONE"};
 }
 function accept(receipt,saved,ctx,approved){let wanted=currentReceipt(saved,ctx,approved);return wanted!==null&&eq(receipt,wanted);}
 function classify(keys,point,x,y){
  const a=point[S(keys[0])],b=point[S(keys[1])];if(a===undefined||b===undefined)return "UNKNOWN";
  return a<=x?"INACTIVE":b<=y?"PASS":"FAIL";
 }
 for(let a of refs)for(let b of refs)for(let t of times)for(let u of times)for(let x of [1,2])for(let y of [1,2]){
  let mentions=[[a,t],[b,u]],saved={id:S([mentions,x,y]),instance:original.instance,grant:original.grant,keys:newKeys(mentions,original)};
  let old=currentReceipt(saved,original,true);assert(old,"initial");O.histories++;
  const modes=[
   ["reorder",{order:["B#1","A#1"]},true],
   ["month_roll",{current:"2026-12",next:"2027-01",months:["2026-11","2026-12","2027-01"]},true],
   ["remove_A",{order:["B#1"],entities:["B#1"]},true],
   ["replace_A",{order:["A#2","B#1"],entities:["A#2","B#1"]},true],
   ["expire_Nov",{months:["2026-12","2027-01"],current:"2026-12",next:"2027-01"},true],
   ["grant_changed",{grant:"g2"},true],
   ["instance_changed",{instance:"s2"},true],
   ["no_migration_approval",{},false],
   ["unrelated_revision",{},true]
  ];
  for(let [mode,delta,approved] of modes){
   let ctx={...original,...delta,rev:2},receipt=currentReceipt(saved,ctx,approved);
   // Reference eligibility expressed in terms of event-specific effects.
   let mentionsA=saved.keys.some(k=>k[0]==="A#1"),nov=saved.keys.some(k=>k[1]==="2026-11");
   let expected=!(["grant_changed","instance_changed","no_migration_approval"].includes(mode)||(mentionsA&&["remove_A","replace_A"].includes(mode))||(nov&&mode==="expire_Nov"));
   assert(!!receipt===expected,"carry eligibility");O.transitionChecks++;
   assert(!accept(old,saved,ctx,approved),"old receipt");O.oldReceiptRejected++;
   if(!approved)O.explicitMigrationDenied++;
   if(!receipt){O.carryBlocked++;continue;}
   O.carryEligible++;assert(accept(receipt,saved,ctx,approved),"fresh");O.freshReceiptChecks++;
   assert(eq(receipt.keys,saved.keys),"stable identity");
   O.blanketInvalidationLosesSupportedContinuation++;
   let weak=newKeys(mentions,ctx);
   // Only compare actual complete numeric points on union of old/new keys;
   // missing new reference intentionally yields UNKNOWN.
   let all=[...new Set([...receipt.keys,...weak].filter(k=>k[0]&&ctx.entities.includes(k[0])&&ctx.months.includes(k[1])).map(S))];
   for(let n=0;n<4**all.length;n++){
    let p=Object.fromEntries(all.map((k,i)=>[k,Math.floor(n/4**i)%4]));
    let av=p[S(saved.keys[0])],bv=p[S(saved.keys[1])],ref=av>x?(bv>y?"FAIL":"PASS"):"INACTIVE";
    let got=classify(receipt.keys,p,x,y);assert(got===ref,"calculation");
    let wrong=classify(weak,p,x,y);O.pointChecks++;
    if(wrong!==got){O.weakRebindingWrong++;if(got==="FAIL"&&["INACTIVE","PASS"].includes(wrong))O.weakRebindingUnsafePass++;else if(wrong==="FAIL"&&["INACTIVE","PASS"].includes(got))O.weakRebindingFalseFail++;else O.weakRebindingOther++;}
   }
  }
 }
 return O;
}
console.log(study())
```
Actual output {"histories":256,"transitionChecks":2304,"carryEligible":960,"carryBlocked":1344,"freshReceiptChecks":960,"oldReceiptRejected":2304,"pointChecks":65856,"weakRebindingWrong":29992,"weakRebindingUnsafePass":6892,"weakRebindingFalseFail":6892,"weakRebindingOther":16208,"blanketInvalidationLosesSupportedContinuation":960,"explicitMigrationDenied":256}.