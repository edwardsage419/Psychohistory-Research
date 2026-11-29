# v0.8 native interface migration audit and multi-source snapshot boundary
2026-11-29. Main 43895ffe17a6de0240d212854ace6ea819489f69, PR63 open draft, actual head 734686980b19da9291bdd08b67d4e2519c011acf, reported mergeable=false. Compare merge base 82803894d9adf4a2a8bd7b8ff4ceaf4ba58da430: candidate ahead 3, main ahead 144; 167 candidate changed paths (150 added,17 modified), 144 main paths (all added), no exact or ancestor/descendant path intersection in returned lists. No merge simulation, branch rules review or CI execution; combined status returned empty list, not pass. Reason for mergeable=false UNKNOWN; path disjointness suggests low direct textual conflict, not proof of compatibility. No git writes outside this research report.
## Actual source audit (fixed PR head, full connector reads; no native execution)
- decision_parser_registry.py ba28b0cd86a873d294f05d7cf3b3b8c80c5ad3b8 lines 76–111: propose grounds source spans and labels; output authority NONE; no semantic field/role validation or native claim injection from extension. Keep candidate adapter isolated; host maps qualified relation and obligation separately, confirms existing ledger. No automatic interpretation of ungrounded fields.
- decision_conversation.py 3d961454e971b9d505606e9b0156dcb280fd6587 lines 371–484: confirm checks active provisional claim IDs, explicit supersedes, clears old selection/plan, increments revision and computes; _project uses blocking_obligations, blocking_constraints, confirmed options and context, build_state, scenario basis; _compute calls existing hub only when state confirmed. Lines 727–753 receipt is descriptive hash, external_verification NOT_CONNECTED. No new production qualification inferred. Host-native bridge should extend this authoritative path, never parallel ledger; require source currentness and dependency membership before projection, after compute and at authorized publication.
- decision_knowledge_updates.py b76320ef7633dd5148da5dac525faddd9b584c10 lines 115–141,171–295: ParameterScope subject/metric/unit/horizon/scenario/purpose, QualifiedParameter binds source/version/payload/date/currentness. PublicFactCache set_source/withdraw/commit drop relevant tickets; qualify verifies outside lock then rechecks source object/freshness; resolve validates scope+epoch+freshness under cache lock. Individually sound boundary intent, not host-wide atomic receipt. A ticket must be resolved again under current host state; no assertion that existing product already uses this route. Actual source authenticity and scope semantics rely on trusted verify callback; no auto parameter admission.
- decision_composition.py aea376e8c94a4959bee1afd5e8a6b8c785060d42 lines 29–63,125–146: CompositionScope instance/auth/evidence/revision/domain/unit/horizon/exhaustive/worlds, purpose restricted isolated_research_replay. GroupedPort versions and shared scope; absent world unknown, threshold null distinct. Do not treat port join as full multistage policy solver; new candidate adapter needs explicit information partition and actual resource ledger, candidate remains NOT_ADMITTED/NONE.
- decision_resources.py 27e6151f1f909ea0076142126fa93ac4a9bb2fb4: inspected definitions of CashEvent/CashState/ResourceState, CashObligation/JointResourceInput, evaluate_joint_resources and limited frontier endpoints. Reuse existing ledger, preserve fixed action/observed vs forecast/fee identity; no claim all semantics already supported. Detailed behavior of these definitions not re-executed.
## New synthetic experiment: two qualified source reads and sequential rechecks
Two parameters, host generation, grant and domain. Events a/b initial reads, ra/rb sequential final rereads, one host change, publication. Both initial reads before both rereads and both rereads before publication. All event orders, five change types (value+version, same value+version, withdrawal, grant, domain). Change increments generation. Compare independently rechecked snapshots and numeric-only check against coherent current snapshot at publication. Atomically checked model is equivalent to reference by definition; this is a contract counterexample, NOT native thread, cache or storage implementation. Some initial read pairs mix host generations. A real multi-store host may need one linearization boundary or a monotone version protocol with fail-closed revalidation; independently resolving each source or comparing values is insufficient. Must include complete expected domain, not only returned values. Existing earlier cross-revision report already establishes atomic publication concept; narrow new application to separate source qualification and joint port creation. No independent scientific evidence, user or runtime.
```js
function experiment(){
 const o={schedules:0,coherentAtInitialRead:0,mixedInitial:0,staleAtPublish:0,weakRecheckAccept:0,weakRecheckFalseAccept:0,atomicAccept:0,atomicFalseAccept:0,valueOnlyFalseAccept:0,withdrawalFalseAccept:0,controls:0};
 const events=["a","b","ra","rb","change","publish"];
 function permutations(xs){if(!xs.length)return [[]];return xs.flatMap((x,i)=>permutations(xs.filter((_,j)=>i!==j)).map(p=>[x,...p]))}
 for(const order of permutations(events)){
  let ix=e=>order.indexOf(e);
  if(!(ix("a")<ix("ra")&&ix("b")<ix("rb")&&Math.max(ix("a"),ix("b"))<Math.min(ix("ra"),ix("rb"))&&Math.max(ix("ra"),ix("rb"))<ix("publish")))continue;
  for(const mode of ["changed_values","same_values","withdraw_a","grant_change","domain_change"]){
   let host={generation:0,grant:0,domain:0,params:[{version:0,value:2},{version:0,value:3}]};
   const clone=x=>JSON.parse(JSON.stringify(x));let first=[],last=[],initialHost=null;
   const read=i=>({generation:host.generation,grant:host.grant,domain:host.domain,p:clone(host.params[i])});
   const equal=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
   for(let e of order){
    if(e==="change"){
     host.generation++;
     if(mode==="changed_values"||mode==="same_values")host.params=host.params.map(p=>({version:p.version+1,value:p.value+(mode==="changed_values"?1:0)}));
     if(mode==="withdraw_a")host.params[0]=null;
     if(mode==="grant_change")host.grant++;
     if(mode==="domain_change")host.domain++;
    }else if(e==="a"||e==="b"){
     let i=e==="a"?0:1;first[i]=read(i);if(!initialHost)initialHost=clone(host);
    }else if(e==="ra"||e==="rb")last[e==="ra"?0:1]=read(e==="ra"?0:1);
    else{
     let coherent=first.every(x=>x.p!==null)&&first[0].generation===first[1].generation;
     let reference=coherent&&first.every((x,i)=>equal(x,read(i)));
     // A weaker final check re-resolves each independent ticket, matching its
     // captured value/source version and grants, but never rechecks collectively.
     let weak=first.every((x,i)=>x.p!==null&&equal(x,last[i]));
     let valueOnly=first.every((x,i)=>x.p!==null&&host.params[i]!==null&&x.p.value===host.params[i].value);
     // Model contract: atomically read the current host snapshot, check all
     // generations and bindings, publish within the same linearization point.
     let atomic=first.every((x,i)=>x.p!==null&&x.generation===host.generation&&x.grant===host.grant&&x.domain===host.domain&&equal(x.p,host.params[i]));
     if(atomic!==reference)throw Error("atomic contract mismatch");
     o.schedules++;o.coherentAtInitialRead+=+coherent;o.mixedInitial+=+(first[0].generation!==first[1].generation);o.staleAtPublish+=+!reference;o.weakRecheckAccept+=+weak;o.weakRecheckFalseAccept+=+(weak&&!reference);o.atomicAccept+=+atomic;o.atomicFalseAccept+=+(atomic&&!reference);o.valueOnlyFalseAccept+=+(valueOnly&&!reference);o.withdrawalFalseAccept+=+(mode==="withdraw_a"&&weak&&!reference);
    }
   }
  }
 }
 return o;
}
console.log(experiment())
```
Actual output {"schedules":120,"coherentAtInitialRead":96,"mixedInitial":20,"staleAtPublish":84,"weakRecheckAccept":56,"weakRecheckFalseAccept":20,"atomicAccept":36,"atomicFalseAccept":0,"valueOnlyFalseAccept":48,"withdrawalFalseAccept":4,"controls":0}. Unused controls counter zero, no separate controls asserted. Counts are synthetic event schedules not probabilities. No new external data or training. Next proposed integration: native RawTurn/ledger confirmation -> current source qualification and complete host domain snapshot -> admitted method or isolated candidate -> result dependency receipt -> atomic release and client scope check. Existing proposal 43895ffe remains research-only. Latest auto-workflow results and unique current handoff not verified, full repository dedup not achieved. No major development, PR merge, deployment or additional costs.
