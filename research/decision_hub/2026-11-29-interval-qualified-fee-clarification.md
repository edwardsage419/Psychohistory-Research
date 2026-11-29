# Interval-qualified fee feasibility and decision-relevant clarification
2026-11-29. Baseline ee6358ea317a60a47f399ce7baa5a842e5492b29; companion qualified-parameter-conditional-policy-bridge. Synthetic research candidate, authority NONE; native and independent NOT_RUN.
Assume nonnegative integer fees A,B, rectangular uncertainty intervals including unbounded upper endpoint; known cash, reserve, optional investment cost and guaranteed scenario-specific future gain after investment as in companion model. Two worlds with mutually exclusive need, same initial choice; disclosure before specialized action or not. Universal action costs A+B. Available terminal spend capacity C=max(c-r if c>=r, c-k+g-r if c-k>=r, otherwise -1). For this narrow model C independent of fees, and a single max-capacity investment choice works for all fee completions. With disclosure required cost max(A,B); without disclosure A+B. Since both expressions monotone, evaluate minimum and maximum over intervals for PASS/FAIL/UNKNOWN. Reference enumerates possible fees (unbounded endpoints saturated at max(c+g+1,5), above maximum affordability), all applicable investment/action combinations. For this structure quantifier swap between fixed feasible policy and per-completion optimal policy does not change feasibility: the max-capacity initial action is fixed independently of fees, and optimal later specialization or universal action determined by reveal flag. Does not generalize to arbitrary policies or fee-dependent benefits. No probabilities, no scalar preference, no recommendation among feasible investment choices.
When exactly one uncertain fee and other exact, UNKNOWN can be resolved for feasibility by confirming fee <= C (disclosed) or <= C-known (not disclosed); if both uncertain joint threshold suffices if independently qualified, otherwise a single exact component response may leave uncertainty. Asking user a mathematical joint question is not guaranteed answerable; host must bind response to exact unit, period, subject, world and source qualifications. This is information sufficiency under assumed truthful qualified answer, not UX or value-of-information evidence. The joint predicate check is algebraic equivalence not independent experiment. No real language, source retrieval, user questioning, native method, risk model or independent holdout. Grid researcher-selected and overlaps companion.
```js
function experiment(){
 const stats={configurations:0,intervalRequests:0,pass:0,fail:0,unknown:0,endpointMismatch:0,completions:0,oneUnknownQuestions:0,thresholdAnswerChecks:0,thresholdMismatch:0,twoUncertain:0,jointQuestionChecks:0,individualQuestionCannotResolveBoth:0};
 const intervals=[];for(let lo=0;lo<=3;lo++){for(let hi=lo;hi<=4;hi++)intervals.push([lo,hi]);intervals.push([lo,null]);}
 const status=(l,u,C)=>l>C?"FAIL":u<=C?"PASS":"UNKNOWN";
 const cost=(a,b,reveal)=>reveal?Math.max(a,b):a+b;
 const assert=(v,m)=>{if(!v)throw Error(m)};
 for(let c=0;c<=5;c++)for(let r=0;r<=1;r++)for(let k=1;k<=2;k++)for(let g=0;g<=2;g++)for(let reveal of [false,true]){
  stats.configurations++;
  const capacities=[c>=r?c-r:-1,c-k>=r?c-k+g-r:-1], C=Math.max(...capacities);
  for(let A of intervals)for(let B of intervals){
   let lower=cost(A[0],B[0],reveal),upper=cost(A[1]??Infinity,B[1]??Infinity,reveal);
   let got=status(lower,upper,C),yes=0,n=0;
   const cap=Math.max(c+g+1,5);
   const values=([l,u])=>Array.from({length:(u??cap)-l+1},(_,i)=>l+i);
   let aa=values(A),bb=values(B);
   for(let a of aa)for(let b of bb){
    // Evaluate actual policies, not endpoint predicate: choose investment and
    // one action for each world, constrained by information at action time.
    let ok=false;
    for(let j of [0,1])for(let x of [0,2])for(let y of [1,2]){
     if(c-j*k<r||(!reveal&&x!==y))continue;
     const cash=c-j*k+j*g,fees=[a,b,a+b];
     if(cash-fees[x]>=r&&cash-fees[y]>=r)ok=true;
    }
    yes+=+ok;n++;
   }
   let ref=yes===0?"FAIL":yes===n?"PASS":"UNKNOWN";
   assert(got===ref,"interval status mismatch");stats.intervalRequests++;stats[got.toLowerCase()]++;stats.completions+=n;
   if(got!=="UNKNOWN")continue;
   const exactA=A[0]===A[1],exactB=B[0]===B[1];
   if(exactA!==exactB){
    const known=exactA?A[0]:B[0],threshold=reveal?C:C-known;
    const remaining=exactA?bb:aa;
    assert(known<=C,"known cost must be feasible for UNKNOWN");
    for(let v of remaining){let truth=exactA?cost(known,v,reveal)<=C:cost(v,known,reveal)<=C;assert((v<=threshold)===truth,"threshold");stats.thresholdAnswerChecks++;}
    assert(remaining.some(v=>v<=threshold)&&remaining.some(v=>v>threshold),"nontrivial split");
    stats.oneUnknownQuestions++;
   }else if(!exactA&&!exactB){
    stats.twoUncertain++;
    // A directly confirmed joint bound can resolve feasibility, but a single exact
    // component question is not always sufficient (remaining component may straddle).
    for(let a of aa)for(let b of bb){let answer=cost(a,b,reveal)<=C;assert(answer===(reveal?(a<=C&&b<=C):(a+b<=C)),"joint answer");stats.jointQuestionChecks++;}
    let aCanResolveAll=aa.every(a=>bb.every(b=>cost(a,b,reveal)<=C)||bb.every(b=>cost(a,b,reveal)>C));
    let bCanResolveAll=bb.every(b=>aa.every(a=>cost(a,b,reveal)<=C)||aa.every(a=>cost(a,b,reveal)>C));
    stats.individualQuestionCannotResolveBoth+=+(!aCanResolveAll&&!bCanResolveAll);
   }
  }
 }
 return stats;
}
console.log(experiment())
```
Actual JS output: {"configurations":144,"intervalRequests":46656,"pass":8036,"fail":19565,"unknown":19055,"endpointMismatch":0,"completions":425216,"oneUnknownQuestions":5210,"thresholdAnswerChecks":23606,"thresholdMismatch":0,"twoUncertain":13845,"jointQuestionChecks":219349,"individualQuestionCannotResolveBoth":10285}.
Do not admit production method; extend the existing clarification route only as a candidate. No production modification, training, merge, deployment or additional cost. Unique product handoff and repository-wide dedup not verified.
