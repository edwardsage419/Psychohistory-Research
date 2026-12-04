# Multi-revision lineage, restriction withdrawal, and bounded completion envelope
2026-12-04 manual research. NOT_ADMITTED; synthetic executed candidate. Main baseline f31a1d0edf753d341dd7624ab7bcdf40f2bb1968; CG02 status ref 14875b53d2fa3ad4a690739ee19a84e135e5b1ac, actual v0.15.22 candidate 2c8f21f6bad9a69a29949884775ae8d04405d848. Read AGENTS, v3.2 and sync policy; prior ambiguous-revision-invariant-decision-claims (blob 9cd8316d6bf395cf8b76504f53966b20027bd6d9); CG02 CURRENT_SOURCE_CONTRACT, SCOPED_HISTORICAL_REVISION and COMPETING_NOMINAL_ROLES; latest 20 main commits, 12 open PR summaries. Search for recent handoff and similar lineage topic returned no matches; unique handoff and full dedup unverified. Previous work covered single edits, complete joint support, historical references and support expansion. This contribution tests multiple correlated edits with live historical identity and a conservative bounded-domain fallback; not a native parser or host patch.

## Model and proof
Three tasks have integer same-unit costs. Four sequential hypothetical edits: first target from D, second from E, third target any, same-as-second or different-from-second; fourth target explicitly refers to first or third. Two hypothetical *qualified* source restrictions can exclude first=A and require third=B. Third-target identity is named 'last' in this prefix implementation, not the fourth target. All targets and cost values are supplied fixture data. No real permission, event timing, unit parsing, real evidence qualification, nested grammar or actual ledger mutation. Cancellation and relative amount edits are not implemented. Complete closed domains are assumptions; open-ended interpretations require UNKNOWN unless a separately justified sound outer bound exists. Empty complete support is CONFLICT, not vacuous PASS. Unqualified restriction ignored in this synthetic conditional calculation, with no new authority. In real host disputed or unqualified evidence requires explicit qualification and diagnosis; do not silently declare actual current feasibility.

Candidate prefix key = (cost vector, first target, current last target). At each stage all future transitions, restrictions and requested claims depend only on this key, stage, and fixed inputs. By induction equivalent prefixes have identical successor-key sets, so dedup preserves complete reachable state set for this grammar. Different numeric-identical prefixes cannot be merged if their live historical references differ. This is limited liveness, not a universal safe key. Future reference to second or source-level audit needs extra lineage. Store original events and provenance separately; no evidence revocation or privacy rights implemented. After third, filters use first and third; after fourth report retains those identities. Retraction replays from pre-restriction support. Reusing narrowed conclusions without requalification is unsafe. Reference directly enumerates i,j,k, applies four sequential assignments and restrictions. Weak top1 and numeric-only baselines intentionally discard paths; not measured product bugs. Classify PASS iff every remaining path fits budget, FAIL iff none fits, UNKNOWN if mixed, CONFLICT if complete support empty.

Bounded completion: even if exact candidates are truncated, a separately supplied complete finite inventory can yield a conservative interval envelope. Start singleton cost intervals; derive supersets A of possible first targets and K of third targets from D, E, relation and current restrictions. Apply interval union for a possible update and strong update only for singleton target. Fourth uses A or K. Induction: each actual target is contained in its stage target set, and each actual updated coordinate stays within its interval. Therefore sum lower and upper bounds enclose all possible bundle costs; upper <= cap implies PASS, lower > cap implies FAIL, provided there is at least one verified admissible path witness. Without witness, an empty/missing support cannot establish feasibility or conflict. The experiment uses a feasible structural path from the top1 shortlist as witness (not a budget feasibility witness); actual host must qualify it. No independent certification of the domain or witness is implemented. An incomplete or unqualified domain returns UNKNOWN. Envelope ignores correlations and may lose useful conclusions, cannot report CONFLICT. Exact candidate and conservative envelope are separate; do not treat shortlist as exhaustive.

## Actual execution
JS isolate, full run including reference and all controls 7223 ms, RSS not measured. 3072 models from 8 initial cost vectors, 4 first masks, 4 second masks, 4 replacement sequences, 3 third relations, 2 fourth references; 4 restriction variants each; 7 nonempty bundles and 3 caps. All counts overlap synthetic configurations. referencePaths and exactStates count final rows (may contain duplicates), not distinct actual histories. Full set equality tested using deduplicated final keys. Withdrawal checks compare all three narrowed variants with original unfiltered support; current authorization flags are fixture inputs. No real-world rate or independent holdout claim. All assertions passed. Weak error counts include incorrect conclusive classification relative to full support; spurious conflict is separate. Envelope conclusive subset exact; abstention count only among exact PASS/FAIL, not conflict/mixed. Same researcher reference and candidate, no independent evaluator.

```json
{
  "models": 3072,
  "variants": 12288,
  "referencePaths": 49152,
  "exactStates": 43648,
  "fullStateSetMatches": 12288,
  "claims": 258048,
  "claimMatches": 258048,
  "conflictVariants": 1984,
  "conflictClaims": 41664,
  "unknownClaims": 45637,
  "passClaims": 106741,
  "failClaims": 64006,
  "top1FalsePass": 13183,
  "top1FalseFail": 10910,
  "top1SpuriousConflict": 130368,
  "numericFalsePass": 5035,
  "numericFalseFail": 4908,
  "numericSpuriousConflict": 7686,
  "withdrawalChecks": 193536,
  "withdrawalStatusChanges": 70567,
  "staleAfterWithdrawalPass": 14853,
  "staleAfterWithdrawalFail": 14050,
  "missingCompletenessControls": 258048,
  "unqualifiedRestrictionControls": 193536,
  "immutabilityControls": 3072,
  "envelopeContainment": 49152,
  "envelopeConclusive": 47666,
  "envelopePass": 33208,
  "envelopeFail": 14458,
  "envelopeWithheldExactConclusive": 123081,
  "envelopeUnqualifiedDomainControls": 258048,
  "envelopeNoWitnessControls": 258048,
  "examples": {
    "top1FalsePass": {
      "x": [
        1,
        1,
        1
      ],
      "D": [
        0
      ],
      "E": [
        1
      ],
      "a": [
        1,
        1,
        2,
        3
      ],
      "r": 0,
      "ref": 0,
      "f": 0,
      "m": 3,
      "b": 4,
      "z": "UNKNOWN",
      "w": "PASS",
      "exact": [
        {
          "x": [
            3,
            1,
            1
          ],
          "first": 0,
          "last": 0
        },
        {
          "x": [
            3,
            2,
            1
          ],
          "first": 0,
          "last": 1
        },
        {
          "x": [
            3,
            1,
            2
          ],
          "first": 0,
          "last": 2
        }
      ],
      "weak": [
        {
          "x": [
            3,
            1,
            1
          ],
          "first": 0,
          "last": 0
        }
      ]
    },
    "top1FalseFail": {
      "x": [
        1,
        1,
        1
      ],
      "D": [
        0
      ],
      "E": [
        1
      ],
      "a": [
        1,
        1,
        2,
        3
      ],
      "r": 0,
      "ref": 1,
      "f": 0,
      "m": 1,
      "b": 2,
      "z": "UNKNOWN",
      "w": "FAIL",
      "exact": [
        {
          "x": [
            3,
            1,
            1
          ],
          "first": 0,
          "last": 0
        },
        {
          "x": [
            1,
            3,
            1
          ],
          "first": 0,
          "last": 1
        },
        {
          "x": [
            1,
            1,
            3
          ],
          "first": 0,
          "last": 2
        }
      ],
      "weak": [
        {
          "x": [
            3,
            1,
            1
          ],
          "first": 0,
          "last": 0
        }
      ]
    },
    "numericFalseFail": {
      "x": [
        1,
        1,
        1
      ],
      "D": [
        0
      ],
      "E": [
        0,
        1
      ],
      "a": [
        1,
        1,
        2,
        3
      ],
      "r": 1,
      "ref": 0,
      "f": 0,
      "m": 3,
      "b": 4,
      "z": "UNKNOWN",
      "w": "FAIL",
      "exact": [
        {
          "x": [
            3,
            1,
            1
          ],
          "first": 0,
          "last": 0
        },
        {
          "x": [
            3,
            2,
            1
          ],
          "first": 0,
          "last": 1
        }
      ],
      "weak": [
        {
          "x": [
            3,
            2,
            1
          ],
          "first": 0,
          "last": 1
        }
      ]
    },
    "numericFalsePass": {
      "x": [
        1,
        1,
        1
      ],
      "D": [
        0
      ],
      "E": [
        0,
        1
      ],
      "a": [
        1,
        1,
        2,
        3
      ],
      "r": 1,
      "ref": 1,
      "f": 0,
      "m": 1,
      "b": 2,
      "z": "UNKNOWN",
      "w": "PASS",
      "exact": [
        {
          "x": [
            3,
            1,
            1
          ],
          "first": 0,
          "last": 0
        },
        {
          "x": [
            1,
            3,
            1
          ],
          "first": 0,
          "last": 1
        }
      ],
      "weak": [
        {
          "x": [
            1,
            3,
            1
          ],
          "first": 0,
          "last": 1
        }
      ]
    }
  }
}
```

## Reproducer
Save code to study.js; run node study.js. Standard JS only, no external model or training.

```js
function study(){
 const ids=[0,1,2], pick=m=>ids.filter(i=>m&(1<<i)), put=(x,i,v)=>x.map((a,j)=>j===i?v:a);
 const assert=(v,m)=>{if(!v)throw Error(m)};
 const key=s=>JSON.stringify([s.x,s.first,s.last]), numeric=s=>JSON.stringify(s.x);
 const unique=(ss,k)=>[...new Map(ss.map(s=>[k(s),s])).values()];
 const totals=(x,m)=>pick(m).reduce((a,i)=>a+x[i],0);
 const classify=(ss,m,b,complete=true)=>!complete?"UNKNOWN":ss.length===0?"CONFLICT":ss.every(s=>totals(s.x,m)<=b)?"PASS":ss.every(s=>totals(s.x,m)>b)?"FAIL":"UNKNOWN";
 const relation=(r,j,k)=>r===0||r===1&&k===j||r===2&&k!==j;
 function prefix(x,D,E,a,r,mode="exact"){
  const dedup=mode==="numeric"?numeric:key;
  const first=mode==="top1"?D.slice(0,1):D, second=mode==="top1"?E.slice(0,1):E;
  let s=unique(first.map(i=>({x:put(x,i,a[0]),first:i,last:i})),dedup);
  s=unique(s.flatMap(z=>second.map(j=>({x:put(z.x,j,a[1]),first:z.first,last:j}))),dedup);
  return unique(s.flatMap(z=>{let K=ids.filter(k=>relation(r,z.last,k));if(mode==="top1")K=K.slice(0,1);return K.map(k=>({x:put(z.x,k,a[2]),first:z.first,last:k}));}),dedup);
 }
 function finish(ss,a,ref,filters){
  return ss.filter(s=>!(filters&1)||s.first!==0).filter(s=>!(filters&2)||s.last===1).map(s=>({x:put(s.x,ref===0?s.first:s.last,a[3]),first:s.first,last:s.last}));
 }
 function oracle(x,D,E,a,r,ref,f){
  let raw=[];
  for(let i of D)for(let j of E)for(let k of ids){
   if(r===1&&k!==j||r===2&&k===j||f&1&&i===0||f&2&&k!==1)continue;
   let t=x.slice();t[i]=a[0];t[j]=a[1];t[k]=a[2];t[[i,k][ref]]=a[3];raw.push({x:t,first:i,last:k});
  }return raw;
 }
 // Conservative completion envelope derived from declared target domains, not top-1 output.
 // Deliberately ignores some correlations. No assertion of conflict based on this abstraction.
 function envelope(x,D,E,a,r,ref,f){
  let A=D.filter(i=>!(f&1)||i!==0),K=ids.filter(k=>(!(f&2)||k===1)&&E.some(j=>relation(r,j,k)));
  if(!A.length||!K.length)return null;
  let bounds=x.map(v=>[v,v]);
  for(let [targets,v] of [[A,a[0]],[E,a[1]],[K,a[2]],[ref===0?A:K,a[3]]]){
   bounds=bounds.map(([lo,hi],i)=>!targets.includes(i)?[lo,hi]:targets.length===1?[v,v]:[Math.min(lo,v),Math.max(hi,v)]);
  }return bounds;
 }
 function bounded(B,witness,m,b,domainQualified=true){
  if(!domainQualified||!B||!witness)return "UNKNOWN";
  let lo=pick(m).reduce((s,i)=>s+B[i][0],0),hi=pick(m).reduce((s,i)=>s+B[i][1],0);
  return hi<=b?"PASS":lo>b?"FAIL":"UNKNOWN";
 }
 const o={models:0,variants:0,referencePaths:0,exactStates:0,fullStateSetMatches:0,claims:0,claimMatches:0,conflictVariants:0,conflictClaims:0,unknownClaims:0,passClaims:0,failClaims:0,top1FalsePass:0,top1FalseFail:0,top1SpuriousConflict:0,numericFalsePass:0,numericFalseFail:0,numericSpuriousConflict:0,withdrawalChecks:0,withdrawalStatusChanges:0,staleAfterWithdrawalPass:0,staleAfterWithdrawalFail:0,missingCompletenessControls:0,unqualifiedRestrictionControls:0,immutabilityControls:0,envelopeContainment:0,envelopeConclusive:0,envelopePass:0,envelopeFail:0,envelopeWithheldExactConclusive:0,envelopeUnqualifiedDomainControls:0,envelopeNoWitnessControls:0,examples:{}};
 const normalize=ss=>[...new Set(ss.map(key))].sort().join("|");
 for(let bm=0;bm<8;bm++)for(let dm of [1,3,5,7])for(let em of [2,3,6,7])for(let a of [[1,1,2,3],[2,1,2,3],[3,2,1,2],[1,2,3,1]])for(let r of [0,1,2])for(let ref of [0,1]){
  let x=ids.map(i=>1+(bm>>i&1)),D=pick(dm),E=pick(em),orig=JSON.stringify(x);o.models++;
  const P=prefix(x,D,E,a,r),T=prefix(x,D,E,a,r,"top1"),N=prefix(x,D,E,a,r,"numeric");
  let old;
  for(let f of [0,1,2,3]){
   let S=finish(P,a,ref,f),O=oracle(x,D,E,a,r,ref,f),Ts=finish(T,a,ref,f),Ns=finish(N,a,ref,f);
   let B=envelope(x,D,E,a,r,ref,f);
   for(let z of O){assert(B&&z.x.every((v,i)=>B[i][0]<=v&&v<=B[i][1]),"envelope containment");o.envelopeContainment++;}
   o.variants++;o.referencePaths+=O.length;o.exactStates+=S.length;
   assert(normalize(S)===normalize(O),"path set");o.fullStateSetMatches++;
   if(!S.length)o.conflictVariants++;
   if(f===0)old=S;
   for(let m=1;m<=7;m++)for(let b of [2,3,4]){
    let z=classify(S,m,b),zO=O.length===0?"CONFLICT":new Set(O.map(s=>pick(m).map(i=>s.x[i]).reduce((u,v)=>u+v,0)<=b)).size===2?"UNKNOWN":pick(m).map(i=>O[0].x[i]).reduce((u,v)=>u+v,0)<=b?"PASS":"FAIL";
    o.claims++;assert(z===zO,"claim");o.claimMatches++;o[{CONFLICT:"conflictClaims",UNKNOWN:"unknownClaims",PASS:"passClaims",FAIL:"failClaims"}[z]]++;
    for(let [label,rows] of [["top1",Ts],["numeric",Ns]]){
     let w=classify(rows,m,b);
     if(w==="PASS"&&z!=="PASS"){o[label+"FalsePass"]++;o.examples[label+"FalsePass"]??={x,D,E,a,r,ref,f,m,b,z,w,exact:S,weak:rows};}
     if(w==="FAIL"&&z!=="FAIL"){o[label+"FalseFail"]++;o.examples[label+"FalseFail"]??={x,D,E,a,r,ref,f,m,b,z,w,exact:S,weak:rows};}
     if(w==="CONFLICT"&&z!=="CONFLICT")o[label+"SpuriousConflict"]++;
    }
    if(f!==0){let restored=classify(old,m,b);let replay=classify(finish(prefix(x,D,E,a,r),a,ref,0),m,b);assert(restored===replay,"withdrawal replay");o.withdrawalChecks++;o.withdrawalStatusChanges+=+(z!==restored);if(z==="PASS"&&restored!=="PASS")o.staleAfterWithdrawalPass++;if(z==="FAIL"&&restored!=="FAIL")o.staleAfterWithdrawalFail++;
     const qualified=false;let allowed=finish(P,a,ref,qualified?f:0);assert(classify(allowed,m,b)===restored,"unqualified");o.unqualifiedRestrictionControls++;
    }
    assert(classify(S,m,b,false)==="UNKNOWN","incomplete support");o.missingCompletenessControls++;
    let w=bounded(B,Ts.length>0,m,b);
    if(w!=="UNKNOWN"){assert(w===z,"envelope unsound");o.envelopeConclusive++;o[w==="PASS"?"envelopePass":"envelopeFail"]++;}
    else if(z==="PASS"||z==="FAIL")o.envelopeWithheldExactConclusive++;
    assert(bounded(B,Ts.length>0,m,b,false)==="UNKNOWN","unqualified domain");o.envelopeUnqualifiedDomainControls++;
    assert(bounded(B,false,m,b)==="UNKNOWN","no witness");o.envelopeNoWitnessControls++;
   }
  }
  assert(JSON.stringify(x)===orig,"mutation");o.immutabilityControls++;
 }
 return o;
}
console.log(JSON.stringify(study(),null,2));
```

## Engineering handoff candidate
Input: base_snapshot_ref, immutable raw-event refs, revision/generation, typed target incarnation domains, edit operator/value/unit/scope, reference-variable liveness, qualified restrictions and their source versions, domain completeness proof, explicit query. Output: conditional support summary, completeness status, conflict vs unknown vs proved claims, calculation witness, dependency identities, authority NONE. When exact search exceeds budget, envelope is allowed only under a justified finite domain and nonempty qualified structural witness; otherwise abstain. A change in interpretation set, source restriction or live references invalidates affected claims and requires current qualification. Actual host must enforce raw-span, session and grant checks, all hard obligations and publication rules, and never write hypothetical edits to trusted ledger. Consumers N/M and CR02/04/05/07/09. Next: genuine natural language candidate generation with Unicode anchors and typed domain construction, then compare source qualification, explicit negation, multi-event references and nonnumeric constraints. No production implementation, independent evaluation, real use or Apple test; no new Codex task, training, merge, deployment or costs. Research decisions: finite integer values, closed three-target universe, four absolute replacements, two restrictions, historical first/third liveness, axis-aligned envelope and top1 baseline. No private data.
