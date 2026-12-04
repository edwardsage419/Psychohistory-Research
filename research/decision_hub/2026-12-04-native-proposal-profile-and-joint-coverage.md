# Native proposal profile and host-qualified joint interpretation coverage
2026-12-04 manual research. NOT_ADMITTED; synthetic executed adapter candidate. Starting main ea33c53f698313d328166487b9ed98e9733b7e07; CG02 state 14875b53d2fa3ad4a690739ee19a84e135e5b1ac, v0.15.22 implementation 2c8f21f6bad9a69a29949884775ae8d04405d848. Read AGENTS, v3.2, sync policy, prior compositional revision token lattice blob e54790654c5604ba1d25487508f881e22454606e; state/backlog, 12 recent main commits and 12 open PR summaries. Recent handoff search empty; full repository dedup and unique handoff unverified.

## Actual source inspection and integration boundary
Pinned native branch, platform/future_model/src/psychohistory:
- decision_parser_registry.py blob 28da3c570f1e80ee25bef7f12690efa7742bfebd, lines 12–97 and 120–235: RawTurn.describe binds SHA256 of UTF-8 raw text, unicode_code_points, session instance, revision, turn index and authority generation; ParserRegistry.propose produces key/status/authority NONE/candidates; _ground validates anchors, roles, scopes and selected quantity schemas with 96-row cap. It does not certify semantic completeness. Do not change meaning of NEEDS_CONFIRMATION. An empty candidate list can be a missing parse, not proof of no obligation.
- decision_sequence_language.py blob a735a649ca83bcd3ccdeaa6c4099168b67ce99fc, lines 82–129, 174–257: bounded ranked BIO paths, quantity and constituent anchors; readings uses selected tags, hybrid_readings reconciles by quantity span. Ranked paths are not exhaustive semantics and rows are not necessarily mutually exclusive full interpretations.
- decision_sequence_fusion.py parse, inspected actual source: version 0.15.22 composes multiple role/scope/quantity passes. decision_revision_discourse.py blob bcfc749497ea1e6ddecefc093b550990480b9abb, lines 1–125: explicit replacement marker, provisional revision target, quantities and roles; restrictive direct scalar path. Do not generalize its direct output to an authorized revision.
- decision_conversation.py blob a76cf8929bd71b19cbdfaac25af6b659e57ccd5d, lines 341–405, 2454–2487, 2642–2677: existing provisional revision pairs, competing revisions, _current_dialogue_sources, confirmed read-only conditional cancellation and named-unit query replay. Reuse source identity, lock, current host revision/authority generation, and specialized evidence checks; do not bypass.
- CG02_REVISION_DISCOURSE, CURRENT_SOURCE_CONTRACT, METHOD_EXECUTION_CONTEXTS and verify_cg02_competing_nominals.py: existing versioned source and calculation receipts; native author report revision 4/10. No native run in this turn; actual source inspect only.

Proposed seam: retain existing parser registry and model, attach an internal batch receipt to exact RawTurn identity plus registered parser artifact identity and output status. An independent trusted host supplies a current typed obligation manifest, candidate domain bounds, joint relation and qualification. Neither full-string coverage nor score margin, parser consensus or union establishes completeness. Distinguish simultaneous obligations from alternative interpretations; preserve cross-turn same/different relations. Unknown additional material alternative from current qualified producer must be adjudicated, not silently discarded; missing producer can be tolerated only when required obligations and complete support are independently established. The experiment assumes host completeness, qualification and exact expected frame rows. It does NOT independently generate or verify host completeness, parse novel natural language, authenticate manifests or obtain user consent. The fixture build strings are NOT real model hashes; raw text identity in fixture is exact structural equality, not SHA or signature. The extra envelope raw/build fields are proposed, not native registry output. Canonical sorting fixes object key order only; not a normative wire canonicalization or untrusted JSON parser. Synthetic frames imitate grounded row shape but were NOT emitted by v0.15.22; exact-profile rejection is deliberately conservative and not a finding that other native shapes are invalid.

## Method
Three optional tasks, same-unit nonnegative integer costs. Two sequential hypothetical absolute replacements with target domains independently given by host, relation any/same/different. Two required source groups (one per edit). Profile accepts exact reviewed revision frame with original Unicode spans and correct current raw/producer identity, NONE authority and NEEDS_CONFIRMATION. In second experiment revision of adapter, unreviewed current extra frame blocks even when matching frame is present; missing, stale, unsupported or failed producer cannot supply a required group. Each group may be supplied by a different producer, with duplicate receipts harmless. In real host a separate authenticated and dependency-bound coverage proof must qualify exclusions and missing producers; current fixture assumes independently complete manifest and models. No actual crypto, registry, evidence qualification, ledger mutation, concurrent publication or source revocation. Inputs are well-formed fixture maps, no comprehensive hostile type/size/Unicode normalization validation. A failed status or unrecognized identity cannot independently authorize output; if other independently qualified inputs satisfy all obligations the fixture can still compute conditionally. Full case distinctions, including unrelated sources, unexpected turns and malformed extra batches, require production design; not an admission protocol.

Enumerate all admissible target pairs (i,j) with joint constraint, apply sequential edits on copy, classify bundle <= cap as PASS when all worlds true, FAIL when all false, UNKNOWN when mixed or host/coverage missing, CONFLICT only when complete qualified joint support empty. Reference separately sums direct per-index replacements over all 9 pairs. Inference conditional on fixture assumptions; authority NONE throughout. No probabilities, no real user action or global optimum. Weak independent-link, missing-group and top1 comparators deliberately simplified, no assertion of measured native product defects. All counts overlapping synthetic checks, no independent real use.

## Actual run
JS tool isolate, full second run with reference, canonical matching, added source/build/session/grant controls and unreviewed extra test: 34909 ms; no RSS measured or device performance claim. 648 models = 8 base cost vectors x 3 first domain masks x 3 second domain masks x 3 link kinds x 3 amount pairs. 28 queries/model (7 bundles x 4 caps). First version separately executed with 18,144 matches and 15 controls; second version below replaces that prototype for further research. 19 named negative controls each evaluated against all queries. The controls share assumptions and are not independent security tests; no native model execution or independent holdout. All assertions passed in the run; verify counts in JSON.

```json
{
  "models": 648,
  "queries": 18144,
  "exactMatches": 18144,
  "pass": 11075,
  "fail": 4039,
  "unknown": 2358,
  "conflict": 672,
  "splitProducerMatches": 18144,
  "duplicateProducerMatches": 18144,
  "keyOrderMatches": 18144,
  "missingGroupBlocked": 18144,
  "staleSourceBlocked": 18144,
  "wrongGenerationBlocked": 18144,
  "wrongIndexBlocked": 18144,
  "wrongSessionBlocked": 18144,
  "unknownModelBlocked": 18144,
  "wrongBuildBlocked": 18144,
  "parserFailureBlocked": 18144,
  "wrongScopeBlocked": 18144,
  "wrongQuantityBlocked": 18144,
  "forgedAuthorityBlocked": 18144,
  "incompleteHostBlocked": 18144,
  "staleHostBlocked": 18144,
  "revokedHostBlocked": 18144,
  "unqualifiedHostBlocked": 18144,
  "malformedAnchorBlocked": 18144,
  "emptyParserBlocked": 18144,
  "overflowBlocked": 18144,
  "unreviewedExtraBlocked": 18144,
  "irrelevantFailureDoesNotBlock": 18144,
  "weakIndependentLinkWrong": 1947,
  "weakIndependentLinkLostConclusive": 1275,
  "weakIndependentLinkFalseConclusive": 672,
  "weakMissingGroupFalseConclusive": 3184,
  "weakTop1FalseConclusive": 1642,
  "unchangedBase": 648,
  "examples": {
    "link": {
      "base": [
        1,
        1,
        1
      ],
      "domains": [
        [
          0
        ],
        [
          1
        ]
      ],
      "link": "same",
      "amounts": [
        1,
        3
      ],
      "bundle": 1,
      "cap": 2,
      "want": "CONFLICT",
      "weak": "PASS"
    }
  }
}
```

## Reproduce
Save as study.js; run node study.js (modern standard JS, Object.hasOwn). No third-party model or training.

```js
function study(){
 const A=(x,m)=>{if(!x)throw Error(m)}, cp=s=>Array.from(s), J=x=>JSON.stringify(x);
 function canonical(x){if(Array.isArray(x))return x.map(canonical);if(x&&typeof x==="object")return Object.fromEntries(Object.keys(x).sort().map(k=>[k,canonical(x[k])]));return x;}
 const C=x=>J(canonical(x)),ids=[0,1,2],pick=m=>ids.filter(i=>m>>i&1);
 const model="sequence_fusion_zh@0.15.22",aux="research_compositional@1.0.0";
 const builds={[model]:"fixture-model-build-1",[aux]:"fixture-aux-build-1"};
 function anchor(t,s){let x=t.indexOf(s);if(x<0)throw Error("source");let start=cp(t.slice(0,x)).length;return {source:s,span:{start,end:start+cp(s).length}};}
 function makeRaw(v,ref,n){let text=`把${ref}的本月费用改为${n}元。`;return {text,session_instance:"fixture-instance",revision:v,turn_index:v-1,authority_generation:1,encoding:"unicode_code_points"};}
 function frame(raw,ref,n){let t=raw.text;return {...anchor(t,t.slice(0,-1)),kind:"revision",reading:"direct",parts:{revision_target:anchor(t,ref+"的本月费用"),reference:anchor(t,ref),time:anchor(t,"本月"),metric:anchor(t,"费用"),operator:anchor(t,"改为"),quantity:anchor(t,n+"元")},scopes:[{kind:"time",...anchor(t,"本月")}]};}
 function grounded(t,a){let s=a?.span;return !!s&&Number.isInteger(s.start)&&Number.isInteger(s.end)&&s.start>=0&&s.end>s.start&&s.end<=cp(t).length&&cp(t).slice(s.start,s.end).join("")===a.source;}
 function receipt(raw,rows,key=model,status="NEEDS_CONFIRMATION"){return {raw:{...raw},key,build:builds[key],status,authority:"NONE",candidates:rows.map(r=>JSON.parse(J(r)))};}
 // A conservative fixture-specific profile, not a replacement of native _ground.
 // All nonmatching, current, registered, valid-status rows need adjudication.
 function inspect(raw,r,wanted){
  if(!Object.hasOwn(builds,r.key)||r.build!==builds[r.key]||r.authority!=="NONE"||r.status!=="NEEDS_CONFIRMATION"||C(r.raw)!==C(raw))return "UNAVAILABLE";
  if(!Array.isArray(r.candidates)||r.candidates.length>96)return "UNAVAILABLE";
  if(!r.candidates.length)return "UNAVAILABLE";
  let good=false;
  for(let row of r.candidates){
   if(!grounded(raw.text,row)||!Object.values(row.parts??{}).every(a=>grounded(raw.text,a))||!(row.scopes??[]).every(a=>grounded(raw.text,a)))return "UNREVIEWED";
   if(C(row)!==C(wanted))return "UNREVIEWED";
   good=true;
  }
  return good?"MATCH":"UNAVAILABLE";
 }
 function solve(ctx,pack,bundle,cap){
  // Actual host supplies completeness, scope and current qualification separately.
  if(!ctx.closed||!ctx.qualified||ctx.rev!==ctx.boundRev||ctx.grant!==ctx.boundGrant||!ctx.domains.every(d=>d.length))return {status:"UNKNOWN",reason:"HOST_SCOPE",authority:"NONE"};
  for(let [i,raw] of ctx.raws.entries()){
   let results=pack.map(p=>inspect(raw,p,ctx.frames[i]));
   if(results.includes("UNREVIEWED"))return {status:"UNKNOWN",reason:"UNREVIEWED_ALTERNATIVE",authority:"NONE"};
   if(!results.includes("MATCH"))return {status:"UNKNOWN",reason:"COVERAGE",authority:"NONE"};
  }
  let sums=[];
  for(let i of ctx.domains[0])for(let j of ctx.domains[1]){
   if(ctx.link==="same"&&i!==j||ctx.link==="different"&&i===j)continue;
   let x=ctx.base.slice();x[i]=ctx.amounts[0];x[j]=ctx.amounts[1];sums.push(pick(bundle).reduce((s,k)=>s+x[k],0));
  }
  if(!sums.length)return {status:"CONFLICT",reason:"EMPTY_JOINT_SUPPORT",authority:"NONE"};
  return {status:sums.every(v=>v<=cap)?"PASS":sums.every(v=>v>cap)?"FAIL":"UNKNOWN",reason:"JOINT",authority:"NONE"};
 }
 function reference(ctx,bundle,cap){
  const S=new Set();
  for(let i=0;i<3;i++)for(let j=0;j<3;j++){
   if(!ctx.domains[0].includes(i)||!ctx.domains[1].includes(j)||ctx.link==="same"&&i!==j||ctx.link==="different"&&i===j)continue;
   let sum=0;for(let k of ids)if(bundle&(1<<k))sum+=k===j?ctx.amounts[1]:k===i?ctx.amounts[0]:ctx.base[k];
   S.add(sum<=cap);
  }
  return S.size===0?"CONFLICT":S.size===2?"UNKNOWN":S.has(true)?"PASS":"FAIL";
 }
 const o={models:0,queries:0,exactMatches:0,pass:0,fail:0,unknown:0,conflict:0,splitProducerMatches:0,duplicateProducerMatches:0,keyOrderMatches:0,missingGroupBlocked:0,staleSourceBlocked:0,wrongGenerationBlocked:0,wrongIndexBlocked:0,wrongSessionBlocked:0,unknownModelBlocked:0,wrongBuildBlocked:0,parserFailureBlocked:0,wrongScopeBlocked:0,wrongQuantityBlocked:0,forgedAuthorityBlocked:0,incompleteHostBlocked:0,staleHostBlocked:0,revokedHostBlocked:0,unqualifiedHostBlocked:0,malformedAnchorBlocked:0,emptyParserBlocked:0,overflowBlocked:0,unreviewedExtraBlocked:0,irrelevantFailureDoesNotBlock:0,weakIndependentLinkWrong:0,weakIndependentLinkLostConclusive:0,weakIndependentLinkFalseConclusive:0,weakMissingGroupFalseConclusive:0,weakTop1FalseConclusive:0,unchangedBase:0,examples:{}};
 for(let bm=0;bm<8;bm++)for(let d of [1,3,7])for(let e of [2,3,7])for(let link of ["any","same","different"])for(let amounts of [[1,3],[3,1],[2,2]]){
  let raws=[makeRaw(1,"那个项目",amounts[0]),makeRaw(2,"备选",amounts[1])],frames=raws.map((r,i)=>frame(r,["那个项目","备选"][i],amounts[i]));
  let ctx={raws,frames,base:ids.map(i=>1+(bm>>i&1)),domains:[pick(d),pick(e)],link,amounts,closed:true,qualified:true,rev:3,boundRev:3,grant:1,boundGrant:1};const before=J(ctx);o.models++;
  const full=[receipt(raws[0],[frames[0]]),receipt(raws[1],[frames[1]])],split=[full[0],receipt(raws[1],[frames[1]],aux)],duplicate=[...full,receipt(raws[0],[frames[0]],aux),receipt(raws[1],[frames[1]],aux)];
  let alter=(fn)=>{let x=JSON.parse(J(full));fn(x[1]);return x;};
  let extra=receipt(raws[1],[{...frames[1],reading:"reported"}],aux);
  let controls=[
   ["missingGroupBlocked",[full[0]],ctx],
   ["staleSourceBlocked",alter(p=>p.raw.text+="。"),ctx],
   ["wrongGenerationBlocked",alter(p=>p.raw.authority_generation=0),ctx],
   ["wrongIndexBlocked",alter(p=>p.raw.turn_index=0),ctx],
   ["wrongSessionBlocked",alter(p=>p.raw.session_instance="other"),ctx],
   ["unknownModelBlocked",alter(p=>p.key="unregistered@1.0.0"),ctx],
   ["wrongBuildBlocked",alter(p=>p.build="different-build"),ctx],
   ["parserFailureBlocked",alter(p=>p.status="PARSER_FAILED"),ctx],
   ["wrongScopeBlocked",alter(p=>p.candidates[0].reading="reported"),ctx],
   ["wrongQuantityBlocked",alter(p=>p.candidates[0].parts.quantity=anchor(raws[1].text,"元")),ctx],
   ["forgedAuthorityBlocked",alter(p=>p.authority="USER_CONFIRMED"),ctx],
   ["incompleteHostBlocked",full,{...ctx,closed:false}],
   ["staleHostBlocked",full,{...ctx,boundRev:2}],
   ["revokedHostBlocked",full,{...ctx,grant:2}],
   ["unqualifiedHostBlocked",full,{...ctx,qualified:false}],
   ["malformedAnchorBlocked",alter(p=>p.candidates[0].parts.reference.span.start++),ctx],
   ["emptyParserBlocked",alter(p=>p.candidates=[]),ctx],
   ["overflowBlocked",alter(p=>p.candidates=Array(97).fill(frames[1])),ctx],
   ["unreviewedExtraBlocked",[...full,extra],ctx]
  ];
  for(let bundle of [1,2,3,4,5,6,7])for(let cap of [2,3,4,5]){
   let got=solve(ctx,full,bundle,cap),want=reference(ctx,bundle,cap);A(got.status===want&&got.authority==="NONE","reference");o.queries++;o.exactMatches++;o[want.toLowerCase()]++;
   A(solve(ctx,split,bundle,cap).status===want,"split");o.splitProducerMatches++;
   A(solve(ctx,duplicate,bundle,cap).status===want,"duplicate");o.duplicateProducerMatches++;
   A(solve(ctx,canonical(full),bundle,cap).status===want,"order");o.keyOrderMatches++;
   for(let [name,p,c] of controls){let z=solve(c,p,bundle,cap);A(z.status==="UNKNOWN"&&z.authority==="NONE",name);o[name]++;}
   A(solve(ctx,[...full,receipt(raws[1],[],aux,"PARSER_FAILED")],bundle,cap).status===want,"independent failure");o.irrelevantFailureDoesNotBlock++;
   let weak=reference({...ctx,link:"any"},bundle,cap);
   if(weak!==want){o.weakIndependentLinkWrong++;if((want==="PASS"||want==="FAIL")&&weak==="UNKNOWN")o.weakIndependentLinkLostConclusive++;if(weak==="PASS"||weak==="FAIL")o.weakIndependentLinkFalseConclusive++;o.examples.link??={base:ctx.base,domains:ctx.domains,link,amounts,bundle,cap,want,weak};}
   let z=ctx.domains[0].map(i=>{let x=ctx.base.slice();x[i]=amounts[0];return pick(bundle).reduce((s,k)=>s+x[k],0)<=cap;});
   let w=z.every(Boolean)?"PASS":z.every(v=>!v)?"FAIL":"UNKNOWN";if(w!==want&&(w==="PASS"||w==="FAIL"))o.weakMissingGroupFalseConclusive++;
   let top=reference({...ctx,domains:ctx.domains.map(x=>x.slice(0,1))},bundle,cap);if(top!==want&&(top==="PASS"||top==="FAIL"))o.weakTop1FalseConclusive++;
  }
  A(J(ctx)===before,"mutation");o.unchangedBase++;
 }
 return o;
}
console.log(JSON.stringify(study(),null,2));
```

## Next research
Use existing sequence/structured output as candidate generator; introduce host-owned coverage and uncertainty certificate binding exact ordered obligation IDs, explicit alternative-group relationships, raw-source receipts, semantic and method versions, qualified data and open-world status. Separate source validity from semantic completeness; do not pretend an exact profile automatically certifies both. Need actual model output fixture and native adapter probe, meaningful completeness approximation with counterexample search, partial claims under independently bounded support, review of receipt publication and invalidation with precise dependencies, and novel language families. Consumers N/M and CR02/04/05/07/09. No new Codex task, training, production modification, merge, deployment, private data, or additional fees. Researcher chose bounded three-task integer model, two absolute edits, fixed direct frame profile, host supplied domains and relation, conservative abstention. Independent evaluation, real use and Apple NOT_RUN.