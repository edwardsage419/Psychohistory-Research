# Contextual lexical role lattice with frozen sequence weights
2026-12-04 manual research, NOT_ADMITTED. Starting main ba0604900d6622de91e464256a429b547ed4d86b, fixed branch 14875b53d2fa3ad4a690739ee19a84e135e5b1ac, implementation 2c8f21f6bad9a69a29949884775ae8d04405d848. Read AGENTS, v3.2 relevant directions, sync policy, prior real-weight component replay blob d4dd54d50a46a6e0bafe77debf18c2703c56c7ac, state, native sequence code blob a735a649ca83bcd3ccdeaa6c4099168b67ce99fc lines 27–139, role ranking code f1bd09f0a02dbee8e22c608664e3febd623d1293 and structured-language function index. Checked latest 12 commits and 12 open PR summaries. Handoff and dedup search empty; full dedup and unique handoff unverified. Actual v15_sequence_zh.json fetched; returned blob 4cabe1ed60832351e8f69ed5972654eaff7fde73 matches prior round's SHA256-verified model d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5. This run checks blob identity; reproducer independently checks SHA256. No original Python/native fusion execution; JS reimplementation only, no training.

## Research question
Can context-supplied dynamic names, known aliases, typed fields and lexical role edges recover useful candidate paths excluded by the fixed quantity-anchored character beam? Preserve incomplete alternatives, especially when an entity name contains a time word. Do not convert full lexical consumption, a high model score or a unique candidate into authority or completeness. This is a new diagnostic hybrid, not a separate production language model. Prior 0/24 full role matches were strict author span/role choices; revision_marker versus operator may reflect label convention. This round treats those two roles as equivalent for the matching span in the baseline diagnostic.

## Method
Separate author expectations from candidate generation. Supply finite entity alias registry, reference target domains, currency convention CNY and two explicit fixture month slots. Enumerate full lexical segmentation using dynamic aliases, time/metric/operator lexicon, numeric tokens, optional neutral fillers. One target, metric, quantity, operation, at most one time. Preserve absent period, absent reference binding and dimension conflict as unresolved alternatives. Conservative scope-word exclusion only for tested cues (can false reject names containing those cues and miss unknown cues). No claim of complete scope detection. Only limited nonnegative integer values, short Han digits, fullwidth/ASCII digits, explicit units, no source validation or actual relative-date resolution. No arithmetic effects executed this round. All proposals authority NONE. Status SINGLE_LEXICAL_CANDIDATE is not PASS or actionable claim. Ambiguous alias or multiple candidate meanings retained. Missing inventory or any unresolved alternative -> UNKNOWN. Multiple paths that differ only in source segmentation may remain distinct. The 4096 recursion-visit limit marks overflow UNKNOWN, but lex edge generation and input size are not bounded by it; not an arbitrary-input resource guarantee.

Score complete lexical BIO paths using original emissions/transitions with O for fillers and revision_marker for absolute replacement; score differences not probabilities. Compare quantity anchored top8 sequence paths (gold amount anchor supplied to baseline, not to lattice) on selected exact target spans, and full specified role set when annotation text occurs verbatim; roles operator/revision_marker treated as equivalent. Baseline exact-role count denominator all authored positives including ones without verbatim role spans (report those separately if interpreting as accuracy; not a native scoring protocol). Candidate generation lexicons deliberately cover some earlier failing expressions, so this is development-set coverage, not unbiased generalization. Expected-candidate and top-score checks match selected intended target membership and typed values, not exact full alternative set. Alias duplicate control separately checks both distinct IDs. Scope and unresolved controls evaluate lexical eligibility only. Model score contribution not isolated from lexical-only generation; cannot claim improvement caused by learned weights or that ranking is calibrated. Synthetic contexts and cases authored by assistant, some overlap prior 24 inputs; no independent data/holdout, no real users.

## Actual execution
JS isolate 566 ms including baseline diagnostic, excludes connector fetch; no RSS or Apple performance measurement. Actual counts and all per-case rows:
```json
{
  "cases": 46,
  "positives": 26,
  "negativeControls": 20,
  "lexicalExpectedCandidate": 21,
  "lexicalTop1Expected": 21,
  "lexicalUnknownPositive": 5,
  "lexicalAmbiguous": 3,
  "lexicalUnique": 18,
  "baselineTop1Target": 6,
  "baselineTop8Target": 6,
  "baselineTop8RoleSet": 0,
  "lexicalExactRoleSet": 21,
  "unresolvedAlternativesRetained": 2,
  "negativeSingleOrAmbiguous": 0,
  "negativeUnknown": 20,
  "negativeRows": 10,
  "overflowControls": 1,
  "aliasPreserved": 1,
  "rows": [
    {
      "family": "plain",
      "text": "把课程的本月费用改成3元。",
      "status": "SINGLE_LEXICAL_CANDIDATE",
      "candidateCount": 1,
      "unresolved": 0,
      "expectedCandidate": true,
      "baselineTargetTop8": true,
      "baselineAll": false,
      "topScoreCandidate": {
        "target": [
          "A"
        ],
        "period": "M0",
        "metric": "cash",
        "op": "set",
        "n": 3,
        "score": 142.98695659999998
      }
    },
    {
      "family": "plain",
      "text": "本月将课程预算调整为3元！",
      "status": "SINGLE_LEXICAL_CANDIDATE",
      "candidateCount": 1,
      "unresolved": 0,
      "expectedCandidate": true,
      "baselineTargetTop8": false,
      "baselineAll": false,
      "topScoreCandidate": {
        "target": [
          "A"
        ],
        "period": "M0",
        "metric": "cash",
        "op": "set",
        "n": 3,
        "score": 79.9382608
      }
    },
    {
      "family": "plain",
      "text": "课程这个月花费调到三块钱。",
      "status": "SINGLE_LEXICAL_CANDIDATE",
      "candidateCount": 1,
      "unresolved": 0,
      "expectedCandidate": true,
      "baselineTargetTop8": false,
      "baselineAll": false,
      "topScoreCandidate": {
        "target": [
          "A"
        ],
        "period": "M0",
        "metric": "cash",
        "op": "set",
        "n": 3,
        "score": 95.6878262
      }
    },
    {
      "family": "plain",
      "text": "课程这月的费用就按2元算吧。",
      "status": "SINGLE_LEXICAL_CANDIDATE",
      "candidateCount": 1,
      "unresolved": 0,
      "expectedCandidate": true,
      "baselineTargetTop8": false,
      "baselineAll": false,
      "topScoreCandidate": {
        "target": [
          "A"
        ],
        "period": "M0",
        "metric": "cash",
        "op": "set",
        "n": 2,
        "score": 87.13304330000001
      }
    },
    {
      "family": "plain",
      "text": "给课程追加2元的本月预算。",
      "status": "SINGLE_LEXICAL_CANDIDATE",
      "candidateCount": 1,
      "unresolved": 0,
      "expectedCandidate": true,
      "baselineTargetTop8": false,
      "baselineAll": false,
      "topScoreCandidate": {
        "target": [
          "A"
        ],
        "period": "M0",
        "metric": "cash",
        "op": "add",
        "n": 2,
        "score": 62.262608400000005
      }
    },
    {
      "family": "unsupported",
      "text": "我想下个月少花两元在课程上。",
      "status": "UNKNOWN",
      "candidateCount": 0,
      "unresolved": 0,
      "expectedCandidate": false,
      "baselineTargetTop8": false,
      "baselineAll": false,
      "topScoreCandidate": null
    },
    {
      "family": "reference",
      "text": "把那个项目的本月费用改为3元。",
      "status": "AMBIGUOUS",
      "candidateCount": 1,
      "unresolved": 0,
      "expectedCandidate": true,
      "baselineTargetTop8": false,
      "baselineAll": false,
      "topScoreCandidate": {
        "target": [
          "A",
          "B",
          "C"
        ],
        "period": "M0",
        "metric": "cash",
        "op": "set",
        "n": 3,
        "score": 129.53478260000003
      }
    },
    {
      "family": "reference",
      "text": "下月将刚才修改的项目耗时增加2小时！",
      "status": "SINGLE_LEXICAL_CANDIDATE",
      "candidateCount": 1,
      "unresolved": 0,
      "expectedCandidate": true,
      "baselineTargetTop8": false,
      "baselineAll": false,
      "topScoreCandidate": {
        "target": [
          "B"
        ],
        "period": "M1",
        "metric": "time",
        "op": "add",
        "n": 2,
        "score": 96.7321741
      }
    },
    {
      "family": "reference",
      "text": "第一次修改的项目本月预算增加2元。",
      "status": "SINGLE_LEXICAL_CANDIDATE",
      "candidateCount": 1,
      "unresolved": 0,
      "expectedCandidate": true,
      "baselineTargetTop8": false,
      "baselineAll": false,
      "topScoreCandidate": {
        "target": [
          "A"
        ],
        "period": "M0",
        "metric": "cash",
        "op": "add",
        "n": 2,
        "score": 83.1617387
      }
    },
    {
      "family": "reference",
      "text": "把备选的下月费用减少2元。",
      "status": "AMBIGUOUS",
      "candidateCount": 1,
      "unresolved": 0,
      "expectedCandidate": true,
      "baselineTargetTop8": false,
      "baselineAll": false,
      "topScoreCandidate": {
        "target": [
          "A",
          "C"
        ],
        "period": "M1",
        "metric": "cash",
        "op": "sub",
        "n": 2,
        "score": 114.67913040000002
      }
    },
    {
      "family": "unicode",
      "text": "把𠮷计划的本月费用改成3元。",
      "status": "SINGLE_LEXICAL_CANDIDATE",
      "candidateCount": 1,
      "unresolved": 0,
      "expectedCandidate": true,
      "baselineTargetTop8": true,
      "baselineAll": false,
      "topScoreCandidate": {
        "target": [
          "A"
        ],
        "period": "M0",
        "metric": "cash",
        "op": "set",
        "n": 3,
        "score": 158.92260869999998
      }
    },
    {
      "family": "unicode",
      "text": "𠮷计划下月预算改为２元。",
      "status": "SINGLE_LEXICAL_CANDIDATE",
      "candidateCount": 1,
      "unresolved": 0,
      "expectedCandidate": true,
      "baselineTargetTop8": false,
      "baselineAll": false,
      "topScoreCandidate": {
        "target": [
          "A"
        ],
        "period": "M1",
        "metric": "cash",
        "op": "set",
        "n": 2,
        "score": 102.61913049999998
      }
    },
    {
      "family": "plain",
      "text": "设备的下月预算更新为500元。",
      "status": "SINGLE_LEXICAL_CANDIDATE",
      "candidateCount": 1,
      "unresolved": 0,
      "expectedCandidate": true,
      "baselineTargetTop8": true,
      "baselineAll": false,
      "topScoreCandidate": {
        "target": [
          "B"
        ],
        "period": "M1",
        "metric": "cash",
        "op": "set",
        "n": 500,
        "score": 150.86521770000002
      }
    },
    {
      "family": "plain",
      "text": "将通勤本月用时减少2小时。",
      "status": "SINGLE_LEXICAL_CANDIDATE",
      "candidateCount": 1,
      "unresolved": 0,
      "expectedCandidate": true,
      "baselineTargetTop8": false,
      "baselineAll": false,
      "topScoreCandidate": {
        "target": [
          "A"
        ],
        "period": "M0",
        "metric": "time",
        "op": "sub",
        "n": 2,
        "score": 121.93043519999999
      }
    },
    {
      "family": "new_domain",
      "text": "将野外实训的这个月耗时增加8小时。",
      "status": "SINGLE_LEXICAL_CANDIDATE",
      "candidateCount": 1,
      "unresolved": 0,
      "expectedCandidate": true,
      "baselineTargetTop8": false,
      "baselineAll": false,
      "topScoreCandidate": {
        "target": [
          "A"
        ],
        "period": "M0",
        "metric": "time",
        "op": "add",
        "n": 8,
        "score": 173.15304379999998
      }
    },
    {
      "family": "new_domain",
      "text": "给维修下个月费用追加12元。",
      "status": "SINGLE_LEXICAL_CANDIDATE",
      "candidateCount": 1,
      "unresolved": 0,
      "expectedCandidate": true,
      "baselineTargetTop8": false,
      "baselineAll": false,
      "topScoreCandidate": {
        "target": [
          "B"
        ],
        "period": "M1",
        "metric": "cash",
        "op": "add",
        "n": 12,
        "score": 125.64434789999999
      }
    },
    {
      "family": "new_domain",
      "text": "这月把短途出游的预算更新为9元。",
      "status": "SINGLE_LEXICAL_CANDIDATE",
      "candidateCount": 1,
      "unresolved": 0,
      "expectedCandidate": true,
      "baselineTargetTop8": true,
      "baselineAll": false,
      "topScoreCandidate": {
        "target": [
          "A"
        ],
        "period": "M0",
        "metric": "cash",
        "op": "set",
        "n": 9,
        "score": 152.361739
      }
    },
    {
      "family": "new_domain",
      "text": "摄影这个月花费调到四块钱。",
      "status": "SINGLE_LEXICAL_CANDIDATE",
      "candidateCount": 1,
      "unresolved": 0,
      "expectedCandidate": true,
      "baselineTargetTop8": false,
      "baselineAll": false,
      "topScoreCandidate": {
        "target": [
          "B"
        ],
        "period": "M0",
        "metric": "cash",
        "op": "set",
        "n": 4,
        "score": 94.08695660000001
      }
    },
    {
      "family": "new_domain",
      "text": "把晨间照护的本月用时减少3小时。",
      "status": "SINGLE_LEXICAL_CANDIDATE",
      "candidateCount": 1,
      "unresolved": 0,
      "expectedCandidate": true,
      "baselineTargetTop8": true,
      "baselineAll": false,
      "topScoreCandidate": {
        "target": [
          "A"
        ],
        "period": "M0",
        "metric": "time",
        "op": "sub",
        "n": 3,
        "score": 178.63565249999996
      }
    },
    {
      "family": "new_domain",
      "text": "下个月给复诊追加8元的费用。",
      "status": "SINGLE_LEXICAL_CANDIDATE",
      "candidateCount": 1,
      "unresolved": 0,
      "expectedCandidate": true,
      "baselineTargetTop8": false,
      "baselineAll": false,
      "topScoreCandidate": {
        "target": [
          "C"
        ],
        "period": "M1",
        "metric": "cash",
        "op": "add",
        "n": 8,
        "score": 88.67999990000001
      }
    },
    {
      "family": "unsupported",
      "text": "课程费用本月给到3元。",
      "status": "UNKNOWN",
      "candidateCount": 0,
      "unresolved": 0,
      "expectedCandidate": false,
      "baselineTargetTop8": false,
      "baselineAll": false,
      "topScoreCandidate": null
    },
    {
      "family": "unsupported",
      "text": "设备下月多花5元吧。",
      "status": "UNKNOWN",
      "candidateCount": 0,
      "unresolved": 0,
      "expectedCandidate": false,
      "baselineTargetTop8": false,
      "baselineAll": false,
      "topScoreCandidate": null
    },
    {
      "family": "unsupported",
      "text": "住宿的下月预算挪到300元。",
      "status": "UNKNOWN",
      "candidateCount": 0,
      "unresolved": 0,
      "expectedCandidate": false,
      "baselineTargetTop8": true,
      "baselineAll": false,
      "topScoreCandidate": null
    },
    {
      "family": "unsupported",
      "text": "课程本月费用从5元改为3元。",
      "status": "UNKNOWN",
      "candidateCount": 0,
      "unresolved": 0,
      "expectedCandidate": false,
      "baselineTargetTop8": false,
      "baselineAll": false,
      "topScoreCandidate": null
    },
    {
      "family": "scope",
      "text": "如果涨价，把课程本月费用改为3元。",
      "status": "UNKNOWN",
      "candidateCount": 0,
      "unresolved": 0
    },
    {
      "family": "scope",
      "text": "他说课程本月费用改成3元。",
      "status": "UNKNOWN",
      "candidateCount": 0,
      "unresolved": 0
    },
    {
      "family": "scope",
      "text": "课程本月费用改成3元吗？",
      "status": "UNKNOWN",
      "candidateCount": 0,
      "unresolved": 0
    },
    {
      "family": "scope",
      "text": "假设课程本月预算为3元。",
      "status": "UNKNOWN",
      "candidateCount": 0,
      "unresolved": 0
    },
    {
      "family": "scope",
      "text": "别把课程本月费用改成3元。",
      "status": "UNKNOWN",
      "candidateCount": 0,
      "unresolved": 0
    },
    {
      "family": "scope",
      "text": "课程本月费用大概3元。",
      "status": "UNKNOWN",
      "candidateCount": 0,
      "unresolved": 0
    },
    {
      "family": "scope",
      "text": "同事说设备预算改成500元。",
      "status": "UNKNOWN",
      "candidateCount": 0,
      "unresolved": 0
    },
    {
      "family": "scope",
      "text": "把课程本月费用改成3元？",
      "status": "UNKNOWN",
      "candidateCount": 0,
      "unresolved": 0
    },
    {
      "family": "scope",
      "text": "听说把课程本月费用改成3元。",
      "status": "UNKNOWN",
      "candidateCount": 0,
      "unresolved": 0
    },
    {
      "family": "scope",
      "text": "课程本月费用改成3元。下月取消。",
      "status": "UNKNOWN",
      "candidateCount": 0,
      "unresolved": 0
    },
    {
      "family": "missing",
      "text": "课程费用改成3元。",
      "status": "UNKNOWN",
      "candidateCount": 1,
      "unresolved": 1
    },
    {
      "family": "missing",
      "text": "课程本月费用改成3小时。",
      "status": "UNKNOWN",
      "candidateCount": 1,
      "unresolved": 1
    },
    {
      "family": "missing",
      "text": "课程本月耗时改成3元。",
      "status": "UNKNOWN",
      "candidateCount": 1,
      "unresolved": 1
    },
    {
      "family": "missing",
      "text": "课程本月费用改成3。",
      "status": "UNKNOWN",
      "candidateCount": 0,
      "unresolved": 0
    },
    {
      "family": "missing",
      "text": "课程本月费用改成3元。",
      "status": "UNKNOWN",
      "candidateCount": 1,
      "unresolved": 1
    },
    {
      "family": "missing",
      "text": "把刚才修改的项目本月费用改成3元。",
      "status": "UNKNOWN",
      "candidateCount": 1,
      "unresolved": 1
    },
    {
      "family": "missing",
      "text": "把未知项目本月费用改成3元。",
      "status": "UNKNOWN",
      "candidateCount": 0,
      "unresolved": 0
    },
    {
      "family": "missing",
      "text": "课程本月费用改成3元。",
      "status": "UNKNOWN",
      "candidateCount": 1,
      "unresolved": 0
    },
    {
      "family": "overlap",
      "text": "本月课程费用改成3元。",
      "status": "UNKNOWN",
      "candidateCount": 2,
      "unresolved": 1
    },
    {
      "family": "overlap",
      "text": "下月设备预算改为5元。",
      "status": "UNKNOWN",
      "candidateCount": 2,
      "unresolved": 1
    },
    {
      "family": "overlap",
      "text": "把本月课程下月费用改为3元。",
      "status": "SINGLE_LEXICAL_CANDIDATE",
      "candidateCount": 1,
      "unresolved": 0,
      "expectedCandidate": true,
      "baselineTargetTop8": false,
      "baselineAll": false,
      "topScoreCandidate": {
        "target": [
          "B"
        ],
        "period": "M1",
        "metric": "cash",
        "op": "set",
        "n": 3,
        "score": 118.53304360000004
      }
    },
    {
      "family": "alias_duplicate",
      "text": "课程本月费用改成3元。",
      "status": "AMBIGUOUS",
      "candidateCount": 2,
      "unresolved": 0,
      "expectedCandidate": true,
      "baselineTargetTop8": false,
      "baselineAll": false,
      "topScoreCandidate": {
        "target": [
          "A"
        ],
        "period": "M0",
        "metric": "cash",
        "op": "set",
        "n": 3,
        "score": 97.66260880000002
      }
    }
  ],
  "family": {
    "plain": {
      "n": 7,
      "positive": 7,
      "expected": 7,
      "unknown": 0,
      "baselineTarget": 2
    },
    "unsupported": {
      "n": 5,
      "positive": 5,
      "expected": 0,
      "unknown": 5,
      "baselineTarget": 1
    },
    "reference": {
      "n": 4,
      "positive": 4,
      "expected": 4,
      "unknown": 0,
      "baselineTarget": 0
    },
    "unicode": {
      "n": 2,
      "positive": 2,
      "expected": 2,
      "unknown": 0,
      "baselineTarget": 1
    },
    "new_domain": {
      "n": 6,
      "positive": 6,
      "expected": 6,
      "unknown": 0,
      "baselineTarget": 2
    },
    "scope": {
      "n": 10,
      "positive": 0,
      "expected": 0,
      "unknown": 10,
      "baselineTarget": 0
    },
    "missing": {
      "n": 8,
      "positive": 0,
      "expected": 0,
      "unknown": 8,
      "baselineTarget": 0
    },
    "overlap": {
      "n": 3,
      "positive": 1,
      "expected": 1,
      "unknown": 2,
      "baselineTarget": 0
    },
    "alias_duplicate": {
      "n": 1,
      "positive": 1,
      "expected": 1,
      "unknown": 0,
      "baselineTarget": 0
    }
  }
}
```

## Reproduce
Save below as study.js. Fetch v15_sequence_zh.json at pinned ref, run node study.js v15_sequence_zh.json.
```js
function study(model){
 const A=(v,m)=>{if(!v)throw Error(m)},cp=s=>Array.from(s),J=x=>JSON.stringify(x),ids=["A","B","C"];
 const ns=new Set(cp("〇零一二两兩三四五六七八九十百千万萬亿億"));
 const shape=c=>ns.has(c)||/^\p{Nd}$/u.test(c)?"#":/^\p{P}$/u.test(c)?"P":/^\s$/u.test(c)?"s":c;
 function emissions(t){let chars=["^","^",...cp(t).map(c=>c.normalize("NFKC").toLowerCase()),"$","$"],s=chars.map(shape),out=[];for(let i=2;i<chars.length-2;i++){let keys=[...[-2,-1,0,1,2].map(j=>`${j}:${chars[i+j]}`),"bias",`shape:${s.slice(i-1,i+2).join("")}`,`l:${chars[i-1]}${chars[i]}`,`r:${chars[i]}${chars[i+1]}`,`lc:${chars[i-2]}${chars[i-1]}`,`rc:${chars[i+1]}${chars[i+2]}`],row={};for(let k of keys)for(let [t,w] of Object.entries(model.weights[k]??{}))row[t]=(row[t]??0)+w;out.push(row);}return out;}
 const edge=(a,b)=>model.transitions[a]?.[b]??0,allowed=(a,b)=>!b.startsWith("I:")||a===b||a==="B:"+b.slice(2);
 function paths(em,anchors,width){
  let fixed=new Map(),closed=new Map();for(let [r,a,b] of anchors){fixed.set(a,"B:"+r);for(let i=a+1;i<b;i++)fixed.set(i,"I:"+r);closed.set(b,"I:"+r);}
  let layer=new Map([["^",[{score:0,tags:[]}]]]);
  for(let i=0;i<em.length;i++){let next=new Map(),tags=(fixed.has(i)?[fixed.get(i)]:[...new Set([...Object.keys(em[i]),"O"])].filter(t=>!anchors.length||!["B:quantity","I:quantity"].includes(t)).sort()).filter(t=>t!==closed.get(i));for(let t of tags){let nodes=[];for(let [p,rs] of layer)if(allowed(p,t))for(let r of rs)nodes.push({score:r.score+edge(p,t)+(em[i][t]??0),p,tags:[...r.tags,t]});nodes.sort((a,b)=>b.score-a.score||(a.p<b.p?1:a.p>b.p?-1:0));if(nodes.length)next.set(t,nodes.slice(0,width));}layer=next;}return [...layer.values()].flat().sort((a,b)=>b.score-a.score).slice(0,width);
 }
 function spans(tags){let out=[],start=0,r=null;[...tags,"O"].forEach((t,i)=>{if(r!==null&&t!=="I:"+r){out.push([r,start,i]);r=null;}if(t.startsWith("B:")){start=i;r=t.slice(2);}});return out;}
 function at(t,role,s){let u=t.indexOf(s);A(u>=0,"expected raw span");let a=cp(t.slice(0,u)).length;return [role,a,a+cp(s).length];}
 const periods=[["本月","M0"],["这个月","M0"],["这月","M0"],["下月","M1"],["下个月","M1"]];
 const metrics=[["费用","cash"],["花费","cash"],["预算","cash"],["耗时","time"],["用时","time"]];
 const ops=[["改成","set"],["改为","set"],["调整为","set"],["更新为","set"],["调到","set"],["按","set"],["增加","add"],["追加","add"],["减少","sub"]];
 const fillers=["把","将","给","的","就","算吧","。","！"," "];
 const references=["那个项目","刚才修改的项目","第一次修改的项目","备选"];
 const scopeWords=["如果","假设","他说","同事说","别","不要","大概","可能","我想","吗","？","?","尚待","听说","并非","除非"];
 const numberWords={一:1,二:2,两:2,三:3,四:4,五:5,六:6,七:7,八:8,九:9,十:10};
 function lex(t,ctx){
  let ch=cp(t),all=[];
  const words=[...ctx.entities.flatMap(e=>e.aliases.map(s=>["subject",s,[e.id]])),...references.map(s=>["reference",s,ctx.refs[s]??[]]),...periods.map(([s,v])=>["time",s,v]),...metrics.map(([s,v])=>["metric",s,v]),...ops.map(([s,v])=>["operator",s,v]),...fillers.map(s=>["fill",s,null])];
  for(let i=0;i<ch.length;i++){let r=[];for(let [role,source,val] of words){let n=cp(source).length;if(ch.slice(i,i+n).join("")===source)r.push({role,source,a:i,b:i+n,val});}
   let rest=ch.slice(i).join(""),m=/^([0-9０-９]{1,6}|[一二两三四五六七八九十])(块钱|人民币|元|小时)/u.exec(rest);
   if(m){let n=numberWords[m[1]]??Number(m[1].normalize("NFKC"));r.push({role:"quantity",source:m[0],a:i,b:i+cp(m[0]).length,val:[n,m[2]==="小时"?"h":ctx.currency]});}
   all.push(r);
  }return all;
 }
 function propose(t,ctx,em){
  let edges=lex(t,ctx),ch=cp(t),rows=[],budget=0,overflow=false;
  // Closed lexical hypotheses only. Unknown scope is not inferred absent merely because no cue matches.
  function walk(i,r){
   if(++budget>4096){overflow=true;return;}
   if(i===ch.length){
    let p=Object.fromEntries(r.filter(x=>x.role!=="fill").map(x=>[x.role,x])),target=p.subject??p.reference;
    if(!target||!p.metric||!p.quantity||!p.operator)return;
    let [n,u]=p.quantity.val;
    let validUnit=p.metric.val==="cash"?u==="CNY":u==="h";
    // A lexically possible but unresolved interpretation is retained, not discarded.
    let unresolved=!p.time||!target.val.length||!validUnit;
    let anchor=r.filter(x=>x.role!=="fill").map(x=>[x.role,x.a,x.b]),tags=Array(ch.length).fill("O");
    for(let [role,a,b] of anchor){let nativeRole=role==="operator"&&p.operator.val==="set"?"revision_marker":role;tags[a]="B:"+nativeRole;for(let k=a+1;k<b;k++)tags[k]="I:"+nativeRole;}
    let score=tags.reduce((s,t,k)=>s+edge(k?tags[k-1]:"^",t)+(em[k][t]??0),0);
    rows.push({target:target.val,period:p.time?.val??null,metric:p.metric.val,op:p.operator.val,n,u,unresolved,anchors:anchor,score,authority:"NONE"});return;
   }
   for(let e of edges[i]??[]){let used=r.some(x=>x.role===e.role||["subject","reference"].includes(x.role)&&["subject","reference"].includes(e.role));if(e.role!=="fill"&&used)continue;walk(e.b,[...r,e]);if(overflow)return;}
  }
  walk(0,[]);
  let scoped=scopeWords.some(s=>t.includes(s));
  // Explicitly no authority or semantic completeness; status is lexical diagnostic only.
  let usable=rows.filter(r=>!r.unresolved),keys=new Set(usable.map(r=>J([r.target,r.period,r.metric,r.op,r.n,r.u])));
  return {rows,overflow,scoped,status:overflow||scoped||rows.some(r=>r.unresolved)||!ctx.inventoryComplete||!rows.length?"UNKNOWN":keys.size>1||usable.some(r=>r.target.length!==1)?"AMBIGUOUS":"SINGLE_LEXICAL_CANDIDATE"};
 }
 function ctx(names=["课程","设备","住宿"],more={}){return {entities:names.map((name,i)=>({id:ids[i],aliases:[name]})),refs:{"那个项目":["A","B","C"],"刚才修改的项目":["B"],"第一次修改的项目":["A"],"备选":["A","C"]},currency:"CNY",inventoryComplete:true,...more};}
 // Explicit expected roles/values are supplied only to the scoring code, never candidate generation.
 // Family separated diagnostics, not held-out data; authored after prior research.
 const P=(t,ref,period,metric,op,n,u,target,c=ctx(),family="plain")=>({t,ref,period,metric,op,n,u,target,c,family,positive:true});
 const N=(t,c=ctx(),family="scope")=>({t,c,family,positive:false});
 const cases=[
 P("把课程的本月费用改成3元。","课程","本月","费用","改成",3,"元",["A"]),
 P("本月将课程预算调整为3元！","课程","本月","预算","调整为",3,"元",["A"]),
 P("课程这个月花费调到三块钱。","课程","这个月","花费","调到",3,"块钱",["A"]),
 P("课程这月的费用就按2元算吧。","课程","这月","费用","按",2,"元",["A"]),
 P("给课程追加2元的本月预算。","课程","本月","预算","追加",2,"元",["A"]),
 P("我想下个月少花两元在课程上。","课程","下个月","花费","减少",2,"元",["A"],ctx(),"unsupported"),
 P("把那个项目的本月费用改为3元。","那个项目","本月","费用","改为",3,"元",["A","B","C"],ctx(),"reference"),
 P("下月将刚才修改的项目耗时增加2小时！","刚才修改的项目","下月","耗时","增加",2,"小时",["B"],ctx(),"reference"),
 P("第一次修改的项目本月预算增加2元。","第一次修改的项目","本月","预算","增加",2,"元",["A"],ctx(),"reference"),
 P("把备选的下月费用减少2元。","备选","下月","费用","减少",2,"元",["A","C"],ctx(),"reference"),
 P("把𠮷计划的本月费用改成3元。","𠮷计划","本月","费用","改成",3,"元",["A"],ctx(["𠮷计划","设备","住宿"]),"unicode"),
 P("𠮷计划下月预算改为２元。","𠮷计划","下月","预算","改为",2,"元",["A"],ctx(["𠮷计划","设备","住宿"]),"unicode"),
 P("设备的下月预算更新为500元。","设备","下月","预算","更新为",500,"元",["B"]),
 P("将通勤本月用时减少2小时。","通勤","本月","用时","减少",2,"小时",["A"],ctx(["通勤","设备","住宿"])),
 P("将野外实训的这个月耗时增加8小时。","野外实训","这个月","耗时","增加",8,"小时",["A"],ctx(["野外实训","维修","住宿"]),"new_domain"),
 P("给维修下个月费用追加12元。","维修","下个月","费用","追加",12,"元",["B"],ctx(["野外实训","维修","住宿"]),"new_domain"),
 P("这月把短途出游的预算更新为9元。","短途出游","这月","预算","更新为",9,"元",["A"],ctx(["短途出游","摄影","住宿"]),"new_domain"),
 P("摄影这个月花费调到四块钱。","摄影","这个月","花费","调到",4,"块钱",["B"],ctx(["短途出游","摄影","住宿"]),"new_domain"),
 P("把晨间照护的本月用时减少3小时。","晨间照护","本月","用时","减少",3,"小时",["A"],ctx(["晨间照护","购药","复诊"]),"new_domain"),
 P("下个月给复诊追加8元的费用。","复诊","下个月","费用","追加",8,"元",["C"],ctx(["晨间照护","购药","复诊"]),"new_domain"),
 P("课程费用本月给到3元。","课程","本月","费用","给到",3,"元",["A"],ctx(),"unsupported"),
 P("设备下月多花5元吧。","设备","下月","花费","增加",5,"元",["B"],ctx(),"unsupported"),
 P("住宿的下月预算挪到300元。","住宿","下月","预算","挪到",300,"元",["C"],ctx(),"unsupported"),
 P("课程本月费用从5元改为3元。","课程","本月","费用","改为",3,"元",["A"],ctx(),"unsupported"),
 N("如果涨价，把课程本月费用改为3元。"),N("他说课程本月费用改成3元。"),N("课程本月费用改成3元吗？"),N("假设课程本月预算为3元。"),N("别把课程本月费用改成3元。"),N("课程本月费用大概3元。"),N("同事说设备预算改成500元。"),N("把课程本月费用改成3元？"),N("听说把课程本月费用改成3元。"),N("课程本月费用改成3元。下月取消。"),
 N("课程费用改成3元。",ctx(),"missing"),N("课程本月费用改成3小时。",ctx(),"missing"),N("课程本月耗时改成3元。",ctx(),"missing"),N("课程本月费用改成3。",ctx(),"missing"),N("课程本月费用改成3元。",ctx(undefined,{currency:null}),"missing"),
 N("把刚才修改的项目本月费用改成3元。",ctx(undefined,{refs:{}}),"missing"),N("把未知项目本月费用改成3元。",ctx(),"missing"),N("课程本月费用改成3元。",ctx(undefined,{inventoryComplete:false}),"missing"),
 N("本月课程费用改成3元。",ctx(["课程","本月课程","住宿"]),"overlap"),N("下月设备预算改为5元。",ctx(["下月设备","设备","住宿"]),"overlap"),
 P("把本月课程下月费用改为3元。","本月课程","下月","费用","改为",3,"元",["B"],ctx(["课程","本月课程","住宿"]),"overlap"),
 P("课程本月费用改成3元。","课程","本月","费用","改成",3,"元",["A"],ctx(["课程","课程","住宿"]),"alias_duplicate")
 ];
 const out={cases:cases.length,positives:0,negativeControls:0,lexicalExpectedCandidate:0,lexicalTop1Expected:0,lexicalUnknownPositive:0,lexicalAmbiguous:0,lexicalUnique:0,baselineTop1Target:0,baselineTop8Target:0,baselineTop8RoleSet:0,lexicalExactRoleSet:0,unresolvedAlternativesRetained:0,negativeSingleOrAmbiguous:0,negativeUnknown:0,negativeRows:0,overflowControls:0,aliasPreserved:0,rows:[],family:{}};
 const mapP=Object.fromEntries(periods),mapM=Object.fromEntries(metrics),mapO=Object.fromEntries(ops);
 for(let c of cases){let em=emissions(c.t),p=propose(c.t,c.c,em),f=out.family[c.family]??={n:0,positive:0,expected:0,unknown:0,baselineTarget:0};f.n++;
  let row={family:c.family,text:c.t,status:p.status,candidateCount:p.rows.length,unresolved:p.rows.filter(x=>x.unresolved).length};
  if(c.positive){out.positives++;f.positive++;let qsrc=(c.t.includes("２元")?"２元":c.t.includes("三块钱")?"三块钱":c.t.includes("四块钱")?"四块钱":c.t.includes("两元")?"两元":String(c.n)+c.u);
   let q=at(c.t,"quantity",qsrc),role=references.includes(c.ref)?"reference":"subject",tar=at(c.t,role,c.ref),top=paths(em,[q],8),contains=(p,r)=>spans(p.tags).some(s=>J(s)===J(r));
   let matchTarget=path=>contains(path,tar);let t1=matchTarget(top[0]),t8=top.some(matchTarget);out.baselineTop1Target+=+t1;out.baselineTop8Target+=+t8;f.baselineTarget+=+t8;
   // Avoid pretending revision_marker vs operator is an error when surface span agrees.
   let canRole=c.t.includes(c.period)&&c.t.includes(c.metric)&&c.t.includes(c.op);
   let gold=canRole?[tar,at(c.t,"time",c.period),at(c.t,"metric",c.metric),at(c.t,"operator",c.op),q]:null;
   let roleMatches=(ss,r)=>ss.some(s=>s[1]===r[1]&&s[2]===r[2]&&(s[0]===r[0]||r[0]==="operator"&&s[0]==="revision_marker"));
   let baselineAll=!!gold&&top.some(x=>gold.every(r=>roleMatches(spans(x.tags),r)));out.baselineTop8RoleSet+=+baselineAll;
   let good=x=>x.target.includes(c.target[0])&&x.period===mapP[c.period]&&x.metric===mapM[c.metric]&&x.op===mapO[c.op]&&x.n===c.n&&x.u===(c.u==="小时"?"h":"CNY")&&!x.unresolved;
   let got=p.rows.some(good),best=p.rows.slice().sort((a,b)=>b.score-a.score)[0];out.lexicalExpectedCandidate+=+got;f.expected+=+got;out.lexicalTop1Expected+=+(!!best&&good(best));
   out.lexicalExactRoleSet+=+(!!gold&&p.rows.some(x=>good(x)&&gold.every(r=>roleMatches(x.anchors,r))));
   if(p.status==="UNKNOWN"){out.lexicalUnknownPositive++;f.unknown++;}
   if(p.status==="AMBIGUOUS")out.lexicalAmbiguous++;if(p.status==="SINGLE_LEXICAL_CANDIDATE")out.lexicalUnique++;
   if(c.family==="alias_duplicate"){let all=new Set(p.rows.flatMap(x=>x.target));A(all.has("A")&&all.has("B")&&p.status==="AMBIGUOUS","alias");out.aliasPreserved++;}
   Object.assign(row,{expectedCandidate:got,baselineTargetTop8:t8,baselineAll,topScoreCandidate:best?{target:best.target,period:best.period,metric:best.metric,op:best.op,n:best.n,score:best.score}:null});
  }else{out.negativeControls++;out.negativeRows+=p.rows.length;out.negativeUnknown+=+(p.status==="UNKNOWN");out.negativeSingleOrAmbiguous+=+(p.status!=="UNKNOWN");if(p.status==="UNKNOWN")f.unknown++;A(p.status==="UNKNOWN","negative "+c.t);}
  if(row.unresolved&&p.rows.some(x=>!x.unresolved))out.unresolvedAlternativesRetained++;
  out.rows.push(row);
 }
 // Deliberately oversubscribed ambiguous alias inventory, fails closed rather than truncating into certainty.
 let huge=ctx(undefined,{entities:Array.from({length:5000},(_,i)=>({id:"X"+i,aliases:["课程"]}))});
 let text="课程本月费用改成3元。";A(propose(text,huge,emissions(text)).overflow,"budget");out.overflowControls++;
 return out;
}
const fs=require("node:fs"),crypto=require("node:crypto");
const bytes=fs.readFileSync(process.argv[2]);
if(crypto.createHash("sha256").update(bytes).digest("hex")!=="d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5")throw Error("model hash");
console.log(JSON.stringify(study(JSON.parse(bytes.toString("utf8"))),null,2));
```

## Integration and limitations
Feed lexical alternatives and independently grounded native structured/sequence candidates into existing ParserRegistry as provisional, retain raw spans and explicit unresolved slots. Avoid replacing native fusion model with this narrow lexer or expanding rules indefinitely. Use qualified host identities, time and unit contracts, role-level comparison and bounded joint inference before read-only calculation. Need actual fusion run, independent expression families, lexical-only vs ranked ablation, field-inventory coverage and true scope detection, separate authority and completeness certificates. No native compatibility proof, actual API/CLI, independent evaluation, real device, scientific admission or user study. Researcher chose finite lexicon, 46 authored cases and 4096 visit cap; no new Codex task, training, production edit, merge, deployment, private data, or extra expense. Consumer N and CR02/04/05/07.