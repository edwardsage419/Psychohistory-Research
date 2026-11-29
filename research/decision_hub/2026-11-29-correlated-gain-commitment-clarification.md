# Correlated gains, irreversible commitments and clarification timing
2026-11-29. Baseline de39fc0514f9f8f040998ee67318210d899b6c7b; open PR #63/#62/#61/#60/#59/#54/#52/#51. Read correlated-multistage-information-policy-reference blob 5983a9e65a718dd3f8a1bbfc6800cf0b22f5e25f, interval-qualified-fee-clarification a0973303bb367823a9dad15883b96637ee2856cd, correlated-world-resource-complementarity e48f23cc46fc1cd2644d88098628d00e4b2d2cd4, continuous-shared-parameter-cells 41e3c8af17adf225c9f6ece813c4b804c64b5656. Reuses prior support sets and nonanticipation; new joint mechanism is gain contingent on an irreversible initial investment, later correlated requirement, and before-commitment clarification. Not repository-wide dedup.
## Model
World (t,q) contains gain type and requirement type, complete finite support assumed qualified externally. Initial action wait or invest in type 0/1 for cost k; gain g arrives before later action only if investment matches t. Cash reserve checked immediately after investment and after later cost. Initial type disclosure optional. At second stage t is known, q may or may not be known. Specialized fee a or b; universal fee a+b. If q is hidden and both possibilities remain within observed t group, common universal action required. Within each initial information group there must exist one investment satisfying every world, then compatible later actions. Exact formula chooses each initial group separately; separate oracle enumerates per-world action pairs and checks nonanticipation. Complete support may be sparse; Cartesian product of actual marginal supports is a conservative enlargement, not qualified evidence. Empty support yields unknown/conflict rather than vacuous pass. Pointwise feasibility means every world admits a plan with full foresight; it is not sufficient for shared policy. A question answered before initial commitment partitions worlds by known answer; later disclosure is distinct. Counts of questions require every possible response branch to admit a guaranteed plan; no probability, prediction, value scoring, or claim user can actually know answer. A negative result for this question objective does not mean question has no value for diagnosing impossibility. Source/world truth not tested. 
## Actual executable JS
```js
function experiment(){
const s={cases:0,robust:0,pointwise:0,pointwiseOnly:0,cartesianFalseReject:0,cartesianFalseAccept:0,firstInfoHelps:0,requirementInfoHelps:0,bothInfoHelps:0,neitherSingleButBoth:0,questionGainType:0,questionRequirement:0,questionBoth:0,questionNeither:0,emptySupportRejected:0};
const W=[[0,0],[0,1],[1,0],[1,1]];
function calc(worlds,c,k,g,a,b,res,first,second){
 if(!worlds.length)return null;
 const fee=[a,b,a+b];
 // first gain type becomes known before second action, requirement may still be hidden
 const groups=[...new Set(worlds.map(w=>first?w[0]:0))];
 return groups.every(key=>[0,1,2].some(j=>{
  const S=worlds.filter(w=>(first?w[0]:0)===key);
  let paid=j===0?0:k;
  if(c-paid<res)return false;
  return S.every(([t,q])=>{
   const group=worlds.filter(w=>w[0]===t);
   const need=second||group.every(w=>w[1]===q)?fee[q]:fee[2];
   return c-paid+(j===t+1?g:0)-need>=res;
  });
 }));
}
function oracle(worlds,c,k,g,a,b,res,first,second){
 if(!worlds.length)return null;
 const opts=worlds.map(([t,q])=>{
  let out=[];
  for(let j=0;j<3;j++)for(let z=0;z<3;z++){
   let balance=c-(j? k:0);
   if(balance<res)continue;
   if(j===t+1)balance+=g;
   if(z!==q&&z!==2)continue;
   balance-=[a,b,a+b][z];
   if(balance>=res)out.push([j,z]);
  }
  return out;
 });
 function search(i,chosen){
  if(i===worlds.length)return true;
  const [t,q]=worlds[i];
  return opts[i].some(([j,z])=>chosen.every(([J,Z],l)=>{
   const [T,Q]=worlds[l];
   return ((first&&t!==T)||j===J)&&(t!==T||(second&&q!==Q)||z===Z);
  })&&search(i+1,chosen.concat([[j,z]])));
 }
 return search(0,[]);
}
if(calc([],0,1,1,1,1,0,false,false)===null)s.emptySupportRejected++;
for(let mask=1;mask<16;mask++)for(let c=0;c<=5;c++)for(let k=1;k<=2;k++)for(let g=0;g<=3;g++)for(let a=1;a<=2;a++)for(let b=1;b<=2;b++)for(let res=0;res<=1;res++){
 const worlds=W.filter((_,i)=>(mask>>i)&1);
 const T=new Set(worlds.map(w=>w[0])),Q=new Set(worlds.map(w=>w[1]));
 const rectangle=W.filter(w=>T.has(w[0])&&Q.has(w[1]));
 const args=[c,k,g,a,b,res];const results=[];
 for(let first of [false,true])for(let second of [false,true]){
  const actual=calc(worlds,...args,first,second);
  const ref=oracle(worlds,...args,first,second);
  if(actual!==ref)throw Error("reference mismatch");
  const rect=calc(rectangle,...args,first,second);
  if(rect&&!actual)throw Error("subset monotonicity");
  const point=worlds.every(w=>oracle([w],...args,true,true));
  if(actual&&!point)throw Error("pointwise invariant");
  s.cases++;s.robust+=+actual;s.pointwise+=+point;s.pointwiseOnly+=+(point&&!actual);s.cartesianFalseReject+=+(actual&&!rect);s.cartesianFalseAccept+=+(rect&&!actual);
  results.push(actual);
 }
 const [none,req,type,both]=results;
 s.firstInfoHelps+=+(!none&&type);s.requirementInfoHelps+=+(!none&&req);
 s.bothInfoHelps+=+(!none&&both);s.neitherSingleButBoth+=+(!none&&!req&&!type&&both);
 // Question is answered before any irreversible action. Partition and replan;
 // this is not the same as later disclosure of the requirement.
 if(!none){
  const ask=i=>[...new Set(worlds.map(w=>w[i]))].every(v=>calc(worlds.filter(w=>w[i]===v),...args,false,false));
  const t=ask(0),q=ask(1);s.questionGainType+=+t;s.questionRequirement+=+q;s.questionBoth+=+(t&&q);s.questionNeither+=+(!t&&!q);
 }
}
return s;
}
console.log(experiment());
```
Output {"cases":23040,"robust":14264,"pointwise":15408,"pointwiseOnly":1144,"cartesianFalseReject":320,"cartesianFalseAccept":0,"firstInfoHelps":148,"requirementInfoHelps":496,"bothInfoHelps":596,"neitherSingleButBoth":40,"questionGainType":148,"questionRequirement":536,"questionBoth":120,"questionNeither":1940,"emptySupportRejected":1}. Four information configurations per underlying grid; counts repeat cases and overlap earlier research. No real data, natural-language parsing, native code, actual external evidence, persistence, independent holdout, or resource measurement. Researcher chose model and parameters. Candidate authority NONE; no method admission, production modification, training, merge, deployment, or additional cost. Unique recent product handoff unverified.