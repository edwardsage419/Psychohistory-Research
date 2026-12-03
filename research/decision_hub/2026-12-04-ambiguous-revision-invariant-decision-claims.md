# Ambiguous cross-turn revisions: invariant decision claims and query-local clarification
2026-12-04. Manual research, synthetic candidate, NOT_ADMITTED. Starting main b669944e242bc1aab283058fa94781feb949ac17, CG02 state 14875b53d2fa3ad4a690739ee19a84e135e5b1ac, v0.15.22 execution 2c8f21f6bad9a69a29949884775ae8d04405d848. Read AGENTS.md, formal v3.2, sync policy, current source contract, method execution contexts, competing nominal roles, latest main 25 commits, open PR summaries 61–70 etc, DH backlog, earlier conditional composition, historical carry-forward, cross-plan factor decomposition, support expansion and abstention clarification reports. Unique recent handoff search returned no results; full repository dedup unverified. Existing CG02 reports actual host revision 4/10. This work complements existing correlated support and clarification studies by binding alternative semantic edits to an explicit user-requested claim vector and keeping provisional calculation separate from ledger mutation. It does not repair or rerun the actual host.

## Contract
Three optional tasks with integer same-currency costs and hours; a hypothetical new cost replaces exactly one of a nonempty set of possible targets. The host supplies a COMPLETE set of alternative interpretations, a qualified hypothetical snapshot and the exact requested bundle(s). This is an assumption, not verified NLU, consent, or evidence admission. Original record is immutable; projections have authority NONE. No default guess; never apply mutually exclusive changes jointly. For each interpretation h and bundle a compute cash cost C_h(a), hours T(a), F_h(a) = C_h(a) <= B and T(a) <= L. Claim TRUE iff true in every h, FALSE iff false in every h, otherwise UNKNOWN. Missing completeness, qualification or empty support -> UNKNOWN. Empty contradictory support in a real host also needs a conflict diagnostic. A compound comparison G_h(a,b)= F_h(a) AND F_h(b) AND C_h(a)<C_h(b). Its FALSE is NOT evidence b is cheaper, and may be due to infeasibility; preserve comparability separately. Compare paired worlds, not independent marginal interval extremes. If every paired difference is negative and both are feasible, G is TRUE even if marginal intervals overlap.

For two requested feasibility claims, define the Boolean signature vector v(h). Clarification can stop once all remaining h share v; full semantic identification still required before a real edit can be committed. Unit-cost questions "is target i?" with truthful available answers only. DP V(S)=0 if signature invariant, otherwise min_i [1+max(V({i}),V(S\\{i}))]; singleton value zero. Reference enumerates decision trees under a budget, sharing signatures. Question cost, response qualification, abstention, open-world completeness, arbitrary multi-turn natural language and real preferences are NOT modeled. No probability. A result invariant across supplied hypothetical alternatives is conditional on their completeness and qualification. It cannot imply actual current-state feasibility or authorization to execute. User's objective is the explicit feasibility or cheaper-both-feasible comparison, not a global optimum. Incomplete support must not be treated as exhaustive by default. Existing historical/recovery contracts remain authoritative.

## Actual execution
JavaScript in a tool isolate; elapsed 7967 ms for this full diagnostic including oracle; no RSS measured, no device or production performance claim. Grid: costs and hours independently 1 or 2 for three tasks; budget 2..5; hour cap 1..3; replacement 1..3; seven nonempty target sets; seven nonempty bundles; 42 ordered comparisons. Denominators are overlapping synthetic checks, not independent users or holdout. All asserts passed, separate enumerator agrees on every feasibility and compound comparison; weak baselines intentionally hypothetical, not observed product defects. Paired comparison loss is counted only among true joint comparisons. A question-invariant result does not eliminate required confirmation. Partial negative answer test excludes a target only as qualified hypothetical input. No authorization state implemented.

```json
{
  "models": 2304,
  "supports": 16128,
  "ambiguousSupports": 9216,
  "feasibilityClaims": 112896,
  "comparisonClaims": 677376,
  "ambiguousFeasible": {
    "TRUE": 26914,
    "FALSE": 34241,
    "UNKNOWN": 3357
  },
  "ambiguousComparisons": {
    "TRUE": 17040,
    "FALSE": 340494,
    "UNKNOWN": 29538
  },
  "singleGuessUnsafeFeasible": 1734,
  "universalConjunctionFalseReject": 591,
  "intervalLosesTrueComparison": 2541,
  "pointwisePairChecks": 17040,
  "partialAnswerInvariant": 1119,
  "partialAnswerStillUnknown": 2238,
  "missingQualificationControls": 6912,
  "emptySupportControls": 2304,
  "mutationControls": 16128,
  "multiQueryProfiles": 193536,
  "multiQueryRootConclusive": 175296,
  "clarificationSavedWorstCase": 180384,
  "clarificationOracleMatches": 193536,
  "comparisonNotComparable": 293892,
  "comparisonAllComparableFalse": 37092,
  "comparisonMixedComparable": 9510,
  "examples": {
    "guess": {
      "base": {
        "cost": [
          1,
          1,
          1
        ],
        "hours": [
          1,
          1,
          1
        ],
        "budget": 2,
        "limit": 1
      },
      "targets": [
        0,
        1
      ],
      "amount": 3,
      "a": 2,
      "A": [
        {
          "cost": 1,
          "hours": 1,
          "ok": true
        },
        {
          "cost": 3,
          "hours": 1,
          "ok": false
        }
      ]
    },
    "paired": {
      "base": {
        "cost": [
          1,
          1,
          1
        ],
        "hours": [
          1,
          1,
          1
        ],
        "budget": 3,
        "limit": 2
      },
      "targets": [
        0,
        1
      ],
      "amount": 2,
      "a": 1,
      "b": 5,
      "A": [
        {
          "cost": 2,
          "hours": 1,
          "ok": true
        },
        {
          "cost": 1,
          "hours": 1,
          "ok": true
        }
      ],
      "B": [
        {
          "cost": 3,
          "hours": 2,
          "ok": true
        },
        {
          "cost": 2,
          "hours": 2,
          "ok": true
        }
      ]
    },
    "merge": {
      "base": {
        "cost": [
          1,
          1,
          1
        ],
        "hours": [
          1,
          1,
          1
        ],
        "budget": 3,
        "limit": 2
      },
      "targets": [
        0,
        1
      ],
      "amount": 2,
      "a": 3,
      "A": [
        {
          "cost": 3,
          "hours": 2,
          "ok": true
        },
        {
          "cost": 3,
          "hours": 2,
          "ok": true
        }
      ]
    }
  }
}
```

## Reproduce
Save the exact function below as study.js and add the console.log line (already included). Run node study.js. JS standard library; no third-party AI or training.

```js
function study(){
 const ids=[0,1,2], masks=[1,2,3,4,5,6,7], pick=m=>ids.filter(i=>m&(1<<i));
 const assert=(v,m)=>{if(!v)throw Error(m)};
 const add=(a,m)=>pick(m).reduce((s,i)=>s+a[i],0);
 const status=xs=>xs.every(Boolean)?"TRUE":xs.every(x=>!x)?"FALSE":"UNKNOWN";
 function project(base,targets,amount,complete,qualified){
  if(!complete||!qualified||!targets.length)return null;
  return targets.map(i=>({...base,target:i,cost:base.cost.map((v,j)=>j===i?amount:v),hours:base.hours.slice()}));
 }
 function evaluate(w,m){let cost=add(w.cost,m),hours=add(w.hours,m);return {cost,hours,ok:cost<=w.budget&&hours<=w.limit};}
 function prove(ws,a,b){if(!ws)return {feasible:"UNKNOWN",cheaper:"UNKNOWN",authority:"NONE"};let A=ws.map(w=>evaluate(w,a)),B=ws.map(w=>evaluate(w,b));return {feasible:status(A.map(x=>x.ok)),cheaper:status(A.map((x,i)=>x.ok&&B[i].ok&&x.cost<B[i].cost)),authority:"NONE"};}
 function oracle(base,targets,amount,a,b){
  let f=new Set(),c=new Set();
  for(let t of targets){function tot(m){let cash=0,h=0;for(let i of ids)if(Math.floor(m/2**i)%2){cash+=i===t?amount:base.cost[i];h+=base.hours[i];}return [cash,cash<=base.budget&&h<=base.limit];}
   let x=tot(a),y=tot(b);f.add(x[1]);c.add(x[1]&&y[1]&&x[0]<y[0]);}
  let label=s=>s.size===2?"UNKNOWN":s.has(true)?"TRUE":"FALSE";return [label(f),label(c)];
 }
 const o={models:0,supports:0,ambiguousSupports:0,feasibilityClaims:0,comparisonClaims:0,ambiguousFeasible:{TRUE:0,FALSE:0,UNKNOWN:0},ambiguousComparisons:{TRUE:0,FALSE:0,UNKNOWN:0},singleGuessUnsafeFeasible:0,universalConjunctionFalseReject:0,intervalLosesTrueComparison:0,pointwisePairChecks:0,partialAnswerInvariant:0,partialAnswerStillUnknown:0,missingQualificationControls:0,emptySupportControls:0,mutationControls:0,multiQueryProfiles:0,multiQueryRootConclusive:0,clarificationSavedWorstCase:0,clarificationOracleMatches:0,comparisonNotComparable:0,comparisonAllComparableFalse:0,comparisonMixedComparable:0,examples:{}};
 for(let cm=0;cm<8;cm++)for(let hm=0;hm<8;hm++)for(let budget=2;budget<=5;budget++)for(let limit=1;limit<=3;limit++)for(let amount=1;amount<=3;amount++){
  const base={cost:ids.map(i=>1+((cm>>i)&1)),hours:ids.map(i=>1+((hm>>i)&1)),budget,limit};let before=JSON.stringify(base);o.models++;
  for(let sm=1;sm<8;sm++){
   const targets=pick(sm),ws=project(base,targets,amount,true,true),amb=targets.length>1;o.supports++;o.ambiguousSupports+=+amb;
   const merged={...base,cost:base.cost.map((v,i)=>targets.includes(i)?amount:v)};
   const rows=new Map(masks.map(a=>[a,ws.map(w=>evaluate(w,a))]));
   for(let a of masks){
    let A=rows.get(a),f=status(A.map(x=>x.ok));o.feasibilityClaims++;assert(f===oracle(base,targets,amount,a,a)[0],"feasible");
    if(amb){o.ambiguousFeasible[f]++;if(A[0].ok&&f!=="TRUE"){o.singleGuessUnsafeFeasible++;o.examples.guess??={base,targets,amount,a,A};}
     if(f==="TRUE"&&!evaluate(merged,a).ok){o.universalConjunctionFalseReject++;o.examples.merge??={base,targets,amount,a,A};}
     if(targets.length===3&&f==="UNKNOWN")for(let excluded of targets){let left=targets.filter(i=>i!==excluded),p=prove(project(base,left,amount,true,true),a,a).feasible;assert(p===oracle(base,left,amount,a,a)[0],"partial");o.partialAnswerInvariant+=+(p!=="UNKNOWN");o.partialAnswerStillUnknown+=+(p==="UNKNOWN");}
    }
    for(let b of masks){if(a===b)continue;let B=rows.get(b),r=prove(ws,a,b),ref=oracle(base,targets,amount,a,b);o.comparisonClaims++;assert(r.feasible===ref[0]&&r.cheaper===ref[1]&&r.authority==="NONE","compare");
     if(amb){o.ambiguousComparisons[r.cheaper]++;if(r.cheaper==="TRUE"){o.pointwisePairChecks++;if(Math.max(...A.map(x=>x.cost))>=Math.min(...B.map(x=>x.cost))){o.intervalLosesTrueComparison++;o.examples.paired??={base,targets,amount,a,b,A,B};}}
      // FALSE is negation of the conjunction, not proof that B is cheaper.
      // Track distinct comparability states to prevent erroneous natural-language explanations.
      if(r.cheaper==="FALSE"){let n=A.filter((x,i)=>x.ok&&B[i].ok).length;if(!n)o.comparisonNotComparable++;else if(n===A.length)o.comparisonAllComparableFalse++;else o.comparisonMixedComparable++;}
     }
    }
   }
   assert(JSON.stringify(base)===before,"mutation");o.mutationControls++;
   // Extension: user asks TWO specific feasibility claims. Stop once their
   // truth vector is invariant, not when the latent revision target is unique.
   // All singleton equality questions have unit cost and truthful answers.
   if(amb)for(let a=1;a<=7;a++)for(let b=a+1;b<=7;b++){
    let v=ws.map(w=>JSON.stringify([evaluate(w,a).ok,evaluate(w,b).ok]));
    let initial=Array.from({length:ws.length},(_,i)=>i);
    function conclusive(S){return S.every(i=>v[i]===v[S[0]]);}
    function solve(S){if(conclusive(S))return 0;return Math.min(...S.map(i=>1+solve(S.filter(j=>j!==i))));}
    // Independent exhaustive decision-tree budget feasibility.
    function possible(S,k){if(conclusive(S))return true;if(k===0)return false;return S.some(i=>possible([i],k-1)&&possible(S.filter(j=>j!==i),k-1));}
    let got=solve(initial),expected=0;while(!possible(initial,expected))expected++;
    assert(got===expected,"query budget");o.multiQueryProfiles++;o.clarificationOracleMatches++;o.multiQueryRootConclusive+=+(got===0);o.clarificationSavedWorstCase+=+(got<initial.length-1);
   }
  }
  for(let [c,q,t] of [[false,true,[0,1]],[true,false,[0,1]],[false,false,[0,1]],[true,true,[]]]){
   let r=prove(project(base,t,amount,c,q),1,2);assert(r.feasible==="UNKNOWN"&&r.cheaper==="UNKNOWN"&&r.authority==="NONE","closed");if(!t.length)o.emptySupportControls++;else o.missingQualificationControls++;
  }
 }
 return o;
}
console.log(JSON.stringify(study(), null, 2));
```

## Integration and limitations
Proposed read-only interface: qualified_snapshot_ref, source/authority_generation, semantic_candidate_set_ref, completeness, alternative_edits (original anchors, exact target incarnation, unit, time, conditions), requested_claims, per_interpretation_results, invariant_claims, unresolved_claims, comparability, optional_clarification, authority=NONE. Real host must validate source identities, permissions, units, all hard obligations, expiry, scope and provenance; any revision requires new qualification, no auto-commit, no publication of stale results. No private data; all scenarios authored synthetic with assistant support. Complexity O(H*A^2) for H interpretations and A explicit bundles, before solver costs; exponential action/interpretation count possible. No native API/CLI, trained parser, real data, independent holdout, user/Apple hardware, admission or real consent test; full dedup and unique handoff not verified. Follow-up: connect explicit parse alternatives to qualified host interfaces, bounded support completeness, nested/multi-edit and conflicting/abstaining answers; measure query burden independently. Consumers N, M, CR02/04/05/07/09. No Codex task, production edit, training, merge, deployment, paid resource or additional cost.
