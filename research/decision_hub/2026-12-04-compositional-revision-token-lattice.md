# Compositional token-lattice revision proposals and cross-turn calculation
2026-12-04 manual research. NOT_ADMITTED. Synthetic development candidate. Main baseline d6ef5111da4343e3eb36b9c9e52c59e32b792271, CG02 state 14875b53d2fa3ad4a690739ee19a84e135e5b1ac, v0.15.22 implementation 2c8f21f6bad9a69a29949884775ae8d04405d848. Read AGENTS and sync policy and v3.2 relevant scope; prior multi-revision lineage report blob beffc3693752814692d158a2e7e816bfb9791847; earlier scoped-reference-conditional-projection; CG02 state, CURRENT_SOURCE_CONTRACT, actual decision_nominal_boundaries.py blob a247c58ae7bafe913e147c29bc872f867d14d583. Checked 20 recent commits and 12 open PR summaries. Unique handoff and similar-topic search yielded no matches; full dedup unverified. New contribution is raw input -> dynamically contextual token lattice -> typed candidate edits -> path-local reference binding -> provisional calculation, including relative edits and distinguishable first vs recent target. Does not replace production parser or prove unrestricted NLU.

## Contract and algorithm
Host supplies finite registry of unique entity incarnations and aliases (aliases need not be unique), explicit order, complete eligible field inventory (period, metric, unit, unique field key), nonnegative integer base values; here relative dates are fixed two fixture slots, '元' refers to CNY by explicit fixture convention, not a rule for unknown currencies. Input in restricted controlled Chinese: optional supported opener/possessive, explicit period, metric, absolute/increase/decrease operator, one ASCII integer up to six digits, explicit unit and terminal punctuation. Eight compositional slot patterns, dynamically supplied names. Token edges match literal code-point spans; preserve alternative edges even if same source maps to distinct entities. Enumerate full-consumption paths. Full-coverage within this declared grammar only: inventoryComplete/closed is an ASSUMPTION for research fixtures, not language completeness or evidence qualification. No free-form tokenization, training, general language understanding or inference of complete candidate support in open speech. Production must retain out-of-grammar alternatives, qualify source/authority/subject/date/unit/alias/identity and never set actual completeness simply because grammar consumed string. Missing period, wrong unit, absent history, unknown name, negative resulting value, unsupported attribution/condition/questions cause unknown in tested controls. Incomplete inventory cannot yield conclusive conditional result; no actual source qualification. Field absence in fixture is explicit nonexistence, not missing evidence. Host validity assumptions not comprehensively checked (duplicate IDs/fields, malformed inputs, Unicode normalization, negative/unknown initial values, other currencies, overlapping semantic scopes). '那个项目' maps to all fixture entities; real pragmatics can introduce unregistered or narrower targets. No real user consent.

For each hypothetical path, apply edit to a fresh map, preserve first and recent target and source token spans. Successive calls preserve path-specific history. Candidate authority NONE, no ledger mutation. A qualified finite support of all alternatives is needed to make PASS or FAIL; mixed or incomplete -> UNKNOWN. For bundle sum, exact enumeration over paths; no probabilities, action optimization or user utility. Test oracle uses supplied intended referent IDs and direct assignments, independent of parser, but same author and constructed grammar templates; not an independent holdout. In three-turn oracle first and last become distinguishable via separate second edit. Counting firstLastChangeConclusion compares two alternative third-turn utterances, not product errors. Code-point anchor test checks original contiguous spans and one altered end offset; not cryptographic source identity or native confirmation. First-choice comparator lost alternatives only, not measured false decisions. No dedup in history expansion; exponential path count possible. No parser cap/timeout, resource or security guarantee for arbitrary inputs. Build bounded search and verified completion as next step. No production write/merge/deploy, no Codex task, training, or additional costs.

## Executed results
JS isolate, full run 1808 ms including reference, no RSS or Apple performance claim. Six authored domain inventories (one supplementary Unicode name test), four layouts. 6048 generated single-turn tests, including 648 unknown due to absent eligible fields. 1344 two-turn chains with 16128 cash queries, all matched. Three-turn experiment added to separate first and recent refs: see actual counts. 288 negative controls, 96 executions of 24 deliberately unsupported authored positive paraphrases: zero supported; this is an explicit coverage failure and not a successful generalization metric. No independent data, live user, native host, source admission or real-device verification. All counts overlapping development fixtures; no actual user question reduction or benchmark superiority.

```json
{
  "contexts": 24,
  "singleInputs": 6048,
  "singleExact": 6048,
  "singleUnknown": 648,
  "anchorChecks": 7452,
  "anchorTamperRejected": 7452,
  "weakFirstChoiceLost": 1512,
  "aliasCollisionInputs": 864,
  "chains": 1344,
  "chainExact": 1344,
  "chainStates": 1560,
  "decisionChecks": 16128,
  "decisionMatches": 16128,
  "decisionUnknown": 5040,
  "decisionPass": 6384,
  "decisionFail": 4704,
  "missingInventoryControls": 6048,
  "negativeControls": 288,
  "unsupportedUnexpected": 0,
  "unsupportedDeveloperProbeExecutions": 96,
  "unsupportedDistinctProbes": [
    {
      "raw": "课程这个月花费调到三块钱。",
      "closed": false
    },
    {
      "raw": "我想下个月少花两元在课程上。",
      "closed": false
    },
    {
      "raw": "给课程追加2元的本月预算。",
      "closed": false
    },
    {
      "raw": "课程这月的费用就按2元算吧。",
      "closed": false
    },
    {
      "raw": "租房这个月花费调到三块钱。",
      "closed": false
    },
    {
      "raw": "我想下个月少花两元在租房上。",
      "closed": false
    },
    {
      "raw": "给租房追加2元的本月预算。",
      "closed": false
    },
    {
      "raw": "租房这月的费用就按2元算吧。",
      "closed": false
    },
    {
      "raw": "设备这个月花费调到三块钱。",
      "closed": false
    },
    {
      "raw": "我想下个月少花两元在设备上。",
      "closed": false
    },
    {
      "raw": "给设备追加2元的本月预算。",
      "closed": false
    },
    {
      "raw": "设备这月的费用就按2元算吧。",
      "closed": false
    },
    {
      "raw": "出游这个月花费调到三块钱。",
      "closed": false
    },
    {
      "raw": "我想下个月少花两元在出游上。",
      "closed": false
    },
    {
      "raw": "给出游追加2元的本月预算。",
      "closed": false
    },
    {
      "raw": "出游这月的费用就按2元算吧。",
      "closed": false
    },
    {
      "raw": "照护这个月花费调到三块钱。",
      "closed": false
    },
    {
      "raw": "我想下个月少花两元在照护上。",
      "closed": false
    },
    {
      "raw": "给照护追加2元的本月预算。",
      "closed": false
    },
    {
      "raw": "照护这月的费用就按2元算吧。",
      "closed": false
    },
    {
      "raw": "𠮷计划这个月花费调到三块钱。",
      "closed": false
    },
    {
      "raw": "我想下个月少花两元在𠮷计划上。",
      "closed": false
    },
    {
      "raw": "给𠮷计划追加2元的本月预算。",
      "closed": false
    },
    {
      "raw": "𠮷计划这月的费用就按2元算吧。",
      "closed": false
    }
  ],
  "baseMutationControls": 24,
  "threeTurnChains": 2016,
  "threeTurnMatches": 2016,
  "threeTurnDecisionChecks": 24192,
  "threeTurnDecisionMatches": 24192,
  "firstLastDifferentPaths": 714,
  "firstLastChangeConclusion": 576,
  "examples": {
    "ambiguous": {
      "raw1": "把备选的本月费用改成3元。",
      "raw2": "本月将刚才修改的项目耗时增加2小时！",
      "cap": 9,
      "bundle": [
        0,
        1
      ],
      "got": "UNKNOWN"
    },
    "firstLast": {
      "raw1": "把课程的本月预算改成3元。",
      "raw2": "课程甲本月费用改为4元。",
      "thirdRefs": [
        "第一次修改的项目",
        "刚才修改的项目"
      ],
      "cap": 5,
      "bundle": [
        1
      ],
      "first": "PASS",
      "last": "FAIL"
    }
  }
}
```

## Reproduce
Save as study.js and run node study.js (standard JS). All synthetic inputs authored for this experiment, no third-party data or model.

```js
function study(){
 const assert=(x,m)=>{if(!x)throw Error(m)};
 const cp=s=>Array.from(s), canon=x=>JSON.stringify(x);
 const lex={
  OPEN:[["把",null],["将",null]], JOIN:[["的",null]], P:[["本月",0],["下月",1]],
  M:[["费用","cash"],["预算","cash"],["耗时","time"],["用时","time"]],
  OP:[["改为","set"],["改成","set"],["增加","add"],["减少","sub"]],
  U:[["人民币","CNY"],["元","CNY"],["小时","h"]], END:[["。",null],["！",null]]
 };
 const patterns=[
  ["OPEN","R","JOIN","P","M","OP","N","U","END"],
  ["OPEN","R","P","M","OP","N","U","END"],
  ["P","OPEN","R","JOIN","M","OP","N","U","END"],
  ["P","OPEN","R","M","OP","N","U","END"],
  ["R","JOIN","P","M","OP","N","U","END"],
  ["R","P","M","OP","N","U","END"],
  ["OPEN","R","JOIN","M","OP","N","U","END"],
  ["OPEN","R","M","OP","N","U","END"]
 ];
 const special=[["那个项目","all"],["刚才修改的项目","last"],["第一次修改的项目","first"],["第一项","position0"],["第二项","position1"]];
 function parse(raw,ctx){
  const ch=cp(raw),tokens=new Map();
  const refs=[...special,...ctx.entities.flatMap(e=>e.aliases.map(a=>[a,e.id]))];
  function edges(pos,kind){
   let cacheKey=pos+":"+kind;if(tokens.has(cacheKey))return tokens.get(cacheKey);
   let list=[];
   if(kind==="N"){
    let j=pos;while(j<ch.length&&/^[0-9]$/.test(ch[j]))j++;
    if(j>pos&&j-pos<=6){let source=ch.slice(pos,j).join("");list.push({kind,start:pos,end:j,source,value:Number(source)});}
   }else {
    for(let [source,value] of kind==="R"?refs:lex[kind]??[]){
     let n=cp(source).length;if(ch.slice(pos,pos+n).join("")===source)list.push({kind,start:pos,end:pos+n,source,value});
    }
   }
   tokens.set(cacheKey,list);return list;
  }
  let parses=[];
  for(let p of patterns){function walk(i,pos,seq){if(i===p.length){if(pos===ch.length)parses.push(seq);return;}for(let e of edges(pos,p[i]))walk(i+1,e.end,seq.concat(e));}walk(0,0,[]);}
  return parses;
 }
 function bind(raw,ctx,hist){
  const rows=parse(raw,ctx);let edits=[],unresolved=false;
  for(let row of rows){
   let at=k=>row.find(x=>x.kind===k);
   let r=at("R"),p=at("P"),m=at("M"),op=at("OP"),n=at("N"),u=at("U");
   if(!p||m.value==="cash"&&u.value!=="CNY"||m.value==="time"&&u.value!=="h"){unresolved=true;continue;}
   let ids=r.value==="all"?ctx.entities.map(e=>e.id):r.value==="last"?[hist.last]:r.value==="first"?[hist.first]:r.value==="position0"?[ctx.order[0]]:r.value==="position1"?[ctx.order[1]]:[r.value];
   if(ids.some(id=>id===undefined||!ctx.entities.some(e=>e.id===id))){unresolved=true;continue;}
   for(let id of ids){
    let field=ctx.entities.find(e=>e.id===id).fields.find(f=>f.period===p.value&&f.metric===m.value&&f.unit===u.value);
    if(!field)continue;
    edits.push({id,field:field.key,op:op.value,n:n.value,anchors:row.map(x=>({...x})),authority:"NONE"});
   }
  }
  return {raw,edits,closed:ctx.inventoryComplete&&rows.length>0&&!unresolved&&edits.length>0,parseCount:rows.length};
 }
 function advance(raw,ctx,states){
  let out=[],complete=true;
  for(let s of states){
   let b=bind(raw,ctx,s);if(!b.closed)complete=false;
   for(let e of b.edits){
    let old=s.values[e.field],v=e.op==="set"?e.n:e.op==="add"?old+e.n:old-e.n;
    if(!Number.isSafeInteger(v)||v<0){complete=false;continue;}
    out.push({values:{...s.values,[e.field]:v},first:s.first??e.id,last:e.id,history:s.history.concat(e)});
   }
  }
  return {states:out,closed:complete&&out.length>0};
 }
 const domains=[
  ["课程","课程甲","实训"],["租房","租房甲","通勤"],["设备","设备甲","维修"],
  ["出游","出游甲","住宿"],["照护","照护甲","复诊"],["𠮷计划","𠮷计划甲","资料"]
 ];
 const out={contexts:0,singleInputs:0,singleExact:0,singleUnknown:0,anchorChecks:0,anchorTamperRejected:0,weakFirstChoiceLost:0,aliasCollisionInputs:0,chains:0,chainExact:0,chainStates:0,decisionChecks:0,decisionMatches:0,decisionUnknown:0,decisionPass:0,decisionFail:0,missingInventoryControls:0,negativeControls:0,unsupportedUnexpected:0,unsupportedDeveloperProbeExecutions:0,unsupportedDistinctProbes:[],baseMutationControls:0,threeTurnChains:0,threeTurnMatches:0,threeTurnDecisionChecks:0,threeTurnDecisionMatches:0,firstLastDifferentPaths:0,firstLastChangeConclusion:0,examples:{}};
 function norm(es){return [...new Set(es.map(e=>canon([e.id,e.field,e.op,e.n])))].sort().join("|");}
 function ckAnchors(raw,e){
  let ch=cp(raw);return e.anchors.every((a,i)=>a.start===(i?e.anchors[i-1].end:0)&&a.end>a.start&&ch.slice(a.start,a.end).join("")===a.source)&&e.anchors.at(-1).end===ch.length;
 }
 for(let names of domains)for(let layout of [0,1,2,3]){
  let entities=names.map((name,i)=>({id:"E"+i,aliases:[name,...(i===0||i===2?["备选"]:[])],fields:[0,1].flatMap(p=>["cash","time"].filter(m=>!(layout===1&&i===2&&m==="cash")&&!(layout===2&&i===1&&p===1)&&!(layout===3&&i===0&&m==="time")).map(m=>({key:`E${i}/${p}/${m}`,period:p,metric:m,unit:m==="cash"?"CNY":"h"})))}));
  let ctx={entities,inventoryComplete:true,order:layout%2?["E2","E0","E1"]:["E0","E1","E2"]};
  let values=Object.fromEntries(entities.flatMap((e,i)=>e.fields.map(f=>[f.key,5+i+f.period])));
  let initial={values,history:[]},orig=canon(initial);out.contexts++;
  let refs=[[names[0],[0]],[names[1],[1]],[names[2],[2]],["备选",[0,2]],["那个项目",[0,1,2]],["第一项",[+ctx.order[0][1]]],["第二项",[+ctx.order[1][1]]]];
  const render=[(r,p,m,o,n,u)=>`把${r}的${p}${m}${o}${n}${u}。`,(r,p,m,o,n,u)=>`${p}将${r}${m}${o}${n}${u}！`,(r,p,m,o,n,u)=>`${r}${p}${m}${o}${n}${u}。`];
  function expected(ids,p,m,o,n){return ids.flatMap(i=>{let f=entities[i].fields.find(x=>x.period===p&&x.metric===m);return f?[{id:"E"+i,field:f.key,op:o,n}]:[];});}
  for(let [r,ids] of refs)for(let p of [0,1])for(let m of ["cash","time"])for(let [word,o] of [["改成","set"],["增加","add"],["减少","sub"]])for(let fmt of render){
   let raw=fmt(r,["本月","下月"][p],m==="cash"?"费用":"耗时",word,2,m==="cash"?"元":"小时"),b=bind(raw,ctx,initial),ref=expected(ids,p,m,o,2);out.singleInputs++;
   assert(norm(b.edits)===norm(ref)&&b.closed===(ref.length>0),"single "+raw);out.singleExact++;out.singleUnknown+=+(!b.closed);
   if(r==="备选")out.aliasCollisionInputs++;
   if(b.edits.length>1)out.weakFirstChoiceLost++;
   for(let e of b.edits){assert(e.authority==="NONE"&&ckAnchors(raw,e),"anchor");out.anchorChecks++;let bad={...e,anchors:e.anchors.map((a,i)=>i===0?{...a,end:a.end+1}:a)};assert(!ckAnchors(raw,bad),"tamper");out.anchorTamperRejected++;}
   assert(!bind(raw,{...ctx,inventoryComplete:false},initial).closed,"inventory");out.missingInventoryControls++;
  }
  const shape=s=>canon([s.values,s.first,s.last]);
  const set=ss=>[...new Set(ss.map(shape))].sort().join("|");
  function c(ss,qual,p,bundle,cap){if(!qual||!ss.length)return "UNKNOWN";let costs=ss.map(s=>bundle.map(i=>s.values[`E${i}/${p}/cash`]));if(costs.some(row=>row.some(x=>x===undefined)))return "UNKNOWN";let z=costs.map(row=>row.reduce((u,v)=>u+v,0)<=cap);return z.every(Boolean)?"PASS":z.every(x=>!x)?"FAIL":"UNKNOWN";}
  function oracleClaim(ref,closed,p,bundle,cap){if(!closed||!ref.length||!ref.every(s=>bundle.every(i=>s.values[`E${i}/${p}/cash`]!==undefined)))return "UNKNOWN";let k=new Set();for(let s of ref){let cost=0;for(let i of bundle)cost+=s.values[`E${i}/${p}/cash`];k.add(cost<=cap);}return k.size===2?"UNKNOWN":k.has(true)?"PASS":"FAIL";}
  for(let [r,ids] of refs)for(let p of [0,1])for(let [ref2,which] of [["刚才修改的项目","last"],["第一次修改的项目","first"]])for(let m of ["cash","time"]){
   let raw1=render[0](r,["本月","下月"][p],"费用","改成",3,"元");
   let raw2=render[1](ref2,["本月","下月"][p],m==="cash"?"费用":"耗时","增加",2,m==="cash"?"元":"小时");
   let a=advance(raw1,ctx,[initial]),b=advance(raw2,ctx,a.states),ref=[],closed=true;
   const options=expected(ids,p,"cash","set",3);if(!options.length)closed=false;
   for(let e of options){let next=entities[+e.id[1]].fields.find(f=>f.period===p&&f.metric===m);if(!next){closed=false;continue;}let v={...values};v[e.field]=3;v[next.key]+=2;ref.push({values:v,first:e.id,last:e.id});}
   assert(set(b.states)===set(ref)&&(a.closed&&b.closed)===(closed&&ref.length>0),"chain");
   out.chains++;out.chainExact++;out.chainStates+=b.states.length;
   for(let cap of [5,9,13])for(let bundle of [[0],[1],[0,1],[0,1,2]]){
    let got=c(b.states,a.closed&&b.closed,p,bundle,cap),want=oracleClaim(ref,closed,p,bundle,cap);
    assert(got===want,"math");out.decisionChecks++;out.decisionMatches++;out[{PASS:"decisionPass",FAIL:"decisionFail",UNKNOWN:"decisionUnknown"}[got]]++;
    if(got==="UNKNOWN"&&b.states.length>1)out.examples.ambiguous??={raw1,raw2,cap,bundle,got};
   }
  }
  // Three turns distinguish first and last after TWO independent edits.
  // Both old and new first/last links are computed from actual text.
  for(let [r,ids] of refs)for(let j of [0,1,2])for(let p of [0,1]){
   let period=["本月","下月"][p];
   let raw1=render[0](r,period,"预算","改成",3,"元"),raw2=render[2](names[j],period,"费用","改为",4,"元");
   let a=advance(raw1,ctx,[initial]),b=advance(raw2,ctx,a.states);
   let oracleRows=[[],[]], actual=[], quals=[];
   for(let [k,r3] of ["第一次修改的项目","刚才修改的项目"].entries()){
    let raw3=render[1](r3,period,"预算","增加",2,"元"),d=advance(raw3,ctx,b.states);
    let rows=oracleRows[k],firstOpts=expected(ids,p,"cash","set",3),second=expected([j],p,"cash","set",4),qual=firstOpts.length>0&&second.length>0;
    for(let e of firstOpts)for(let g of second){let v={...values,[e.field]:3,[g.field]:4},target=k===0?e:g;v[target.field]+=2;rows.push({values:v,first:e.id,last:target.id});if(k===0&&e.id!==g.id)out.firstLastDifferentPaths++;}
    const finalQual=a.closed&&b.closed&&d.closed;
    assert(set(d.states)===set(rows)&&finalQual===qual,"three-turn");
    out.threeTurnChains++;out.threeTurnMatches++;actual.push(d.states);quals.push(finalQual);
    for(let cap of [5,9,13])for(let bundle of [[0],[1],[0,1],[0,1,2]]){
     assert(c(d.states,finalQual,p,bundle,cap)===oracleClaim(rows,qual,p,bundle,cap),"three math");out.threeTurnDecisionChecks++;out.threeTurnDecisionMatches++;
    }
   }
   for(let cap of [5,9,13])for(let bundle of [[0],[1],[0,1],[0,1,2]]){
    let x=c(actual[0],quals[0],p,bundle,cap),y=c(actual[1],quals[1],p,bundle,cap);
    if(x!==y){out.firstLastChangeConclusion++;out.examples.firstLast??={raw1,raw2,thirdRefs:["第一次修改的项目","刚才修改的项目"],cap,bundle,first:x,last:y};}
   }
  }
  let n=names[0];
  const controls=[`把${n}本月费用改成2。`,`把${n}本月费用改成2小时。`,`把${n}费用改成2元。`,`如果涨价，把${n}本月费用改成2元。`,`他说把${n}本月费用改成2元。`,`别把${n}本月费用改成2元。`,`把${n}本月费用改成2元？`,`把${n}本月费用改成2元。然后取消。`,`把不存在的项目本月费用改成2元。`,`把刚才修改的项目本月费用改成2元。`,`把${n}本月费用改成2美元。`,`把${n}本月费用减少999元。`];
  for(let raw of controls){let a=advance(raw,ctx,[initial]);assert(!a.closed,"negative "+raw);out.negativeControls++;}
  let probes=[`${n}这个月花费调到三块钱。`,`我想下个月少花两元在${n}上。`,`给${n}追加2元的本月预算。`,`${n}这月的费用就按2元算吧。`];
  for(let raw of probes){let a=advance(raw,ctx,[initial]);out.unsupportedUnexpected+=+a.closed;out.unsupportedDeveloperProbeExecutions++;if(layout===0)out.unsupportedDistinctProbes.push({raw,closed:a.closed});}
  assert(canon(initial)===orig,"mutation");out.baseMutationControls++;
 }
 return out;
}
console.log(JSON.stringify(study(),null,2));
```

## Proposed interface and next action
Reuse existing host source receipt, quantity roles, scope and history APIs; raw_event_ref plus code-point spans, entity incarnation domain, typed field keys, op/value/unit, unresolved reasons, candidate-set provenance and bounded-coverage certificate. Parser proposes only; host qualifies, then separate read-only projection; formal record mutation separately authorized. Prefer lattice as interface for existing learned sequence/structured candidate producers over accumulating this restricted grammar. Next research: inspect actual native proposal structures and build a versioned adapter/coverage receipt that cannot mistake lexical coverage for semantic completeness. Improve paraphrases with compositional lexicon/context and compare genuinely separate expression families; add negation, attribution, condition and missing-source controls, never assume a guessed value. Consumer N, CR02/04/05/07/09. Decision taken by researcher: finite six-domain inventory, integer fixture values, limited slot grammar, currency convention and conservative abstention. Full dedup and unique handoff unverified.