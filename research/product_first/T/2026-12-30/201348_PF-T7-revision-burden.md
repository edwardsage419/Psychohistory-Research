# PF-T7-revision-burden
Original synthetic public development extension, 2026-12-30 UTC. T6 blob 716fb0ba4938a77f546b79a530b26987b741c4c2, HEAD ee8adfefaaab; main 5c72340f1193, CG11 9b2695b698ad. PF33 diagnostic blob 01d5689e70f84e345d8ca1891f48ee451e4be95b read, not executed; its 243/243 formula tie is historical context. Governance files read. Target 404. No external source or private data. Original synthetic script, no external license claim.
Frozen six turns and independent expected labels below: cash threshold 800; date 0 capacity 4..6 crosses 5, date 1 capacity 6..8 guarantees 5; budget 750 fails by 50; 800 exactly passes; revised capacity 4..6 invalidates prior time guarantee. Integer units. Refusal applies to actual_hours only, new date/interval clears scope by explicit synthetic event. All policies receive same facts, refill assumes repeated fields supplied faithfully; actual_hours remains unanswered. Questions count individual field requests, not UI turns. Repeated means known field or previously requested unknown; reentry counts known fields requested again, assumes compliance. Necessary for unconditional time answer only: actual_hours on turns 0 and 5, conditional output requires none. No preference or action inferred.
```js
const turns=[
{cash:900,reserve:100,cost:700,date:0,need:5,lo:4,hi:6,refused:false},
{refused:true},
{date:1,lo:6,hi:8,refused:false},
{cash:750},
{cash:800},
{lo:4,hi:6,refused:false}
];
const expected=[["YES","COND"],["YES","COND"],["YES","YES"],["NO","YES"],["YES","YES"],["YES","COND"]];
const fields=["cash","reserve","cost","date","need","lo","hi"];
for(const policy of ["refill","one","conditional"]){
let s={},correct=0,asked=0,repeat=0,reentry=0,hard=0,priorAsk=new Set(),rows=[];
for(let i=0;i<turns.length;i++){
const d=turns[i];s={...s,...d};
const cash=s.cash-s.reserve>=s.cost?"YES":"NO";
const time=s.lo>=s.need?"YES":s.hi<s.need?"NO":"COND";
let q=[];
if(policy==="refill"&&i>0)q=fields.filter(k=>!(k in d));
if(policy==="one"&&time==="COND"&&!s.refused)q=["actual_hours"];
if(policy==="refill"&&time==="COND"&&!s.refused)q.push("actual_hours");
if(s.refused)q=q.filter(k=>k!=="actual_hours");
for(const k of q){asked++;if(priorAsk.has(k)||fields.includes(k))repeat++;if(fields.includes(k))reentry++;priorAsk.add(k)}
const out=[cash,time];
correct+=out.filter((v,j)=>v===expected[i][j]).length;
hard+=out.filter((v,j)=>v==="YES"&&expected[i][j]!=="YES").length;
rows.push({i,out,q});
}
console.log(JSON.stringify({policy,correct,asked,repeat,reentry,hard,rows}));
}
```
Actual output:
```json
[
  {
    "policy": "refill",
    "correct": 12,
    "asked": 30,
    "repeat": 29,
    "reentry": 28,
    "hard": 0,
    "rows": [
      {
        "i": 0,
        "out": [
          "YES",
          "COND"
        ],
        "q": [
          "actual_hours"
        ]
      },
      {
        "i": 1,
        "out": [
          "YES",
          "COND"
        ],
        "q": [
          "cash",
          "reserve",
          "cost",
          "date",
          "need",
          "lo",
          "hi"
        ]
      },
      {
        "i": 2,
        "out": [
          "YES",
          "YES"
        ],
        "q": [
          "cash",
          "reserve",
          "cost",
          "need"
        ]
      },
      {
        "i": 3,
        "out": [
          "NO",
          "YES"
        ],
        "q": [
          "reserve",
          "cost",
          "date",
          "need",
          "lo",
          "hi"
        ]
      },
      {
        "i": 4,
        "out": [
          "YES",
          "YES"
        ],
        "q": [
          "reserve",
          "cost",
          "date",
          "need",
          "lo",
          "hi"
        ]
      },
      {
        "i": 5,
        "out": [
          "YES",
          "COND"
        ],
        "q": [
          "cash",
          "reserve",
          "cost",
          "date",
          "need",
          "actual_hours"
        ]
      }
    ]
  },
  {
    "policy": "one",
    "correct": 12,
    "asked": 2,
    "repeat": 1,
    "reentry": 0,
    "hard": 0,
    "rows": [
      {
        "i": 0,
        "out": [
          "YES",
          "COND"
        ],
        "q": [
          "actual_hours"
        ]
      },
      {
        "i": 1,
        "out": [
          "YES",
          "COND"
        ],
        "q": []
      },
      {
        "i": 2,
        "out": [
          "YES",
          "YES"
        ],
        "q": []
      },
      {
        "i": 3,
        "out": [
          "NO",
          "YES"
        ],
        "q": []
      },
      {
        "i": 4,
        "out": [
          "YES",
          "YES"
        ],
        "q": []
      },
      {
        "i": 5,
        "out": [
          "YES",
          "COND"
        ],
        "q": [
          "actual_hours"
        ]
      }
    ]
  },
  {
    "policy": "conditional",
    "correct": 12,
    "asked": 0,
    "repeat": 0,
    "reentry": 0,
    "hard": 0,
    "rows": [
      {
        "i": 0,
        "out": [
          "YES",
          "COND"
        ],
        "q": []
      },
      {
        "i": 1,
        "out": [
          "YES",
          "COND"
        ],
        "q": []
      },
      {
        "i": 2,
        "out": [
          "YES",
          "YES"
        ],
        "q": []
      },
      {
        "i": 3,
        "out": [
          "NO",
          "YES"
        ],
        "q": []
      },
      {
        "i": 4,
        "out": [
          "YES",
          "YES"
        ],
        "q": []
      },
      {
        "i": 5,
        "out": [
          "YES",
          "COND"
        ],
        "q": []
      }
    ]
  }
]
```
Interface for N/product: scoped field revisions, dependency invalidation before rendering, reuse unchanged evidence, question scope keyed by date and capacity version, refusal not observation. PF-R cash; PF-P schedule; PF-F retain previous result as historical only. Example: 预算800元刚好够，改期后的时间仍需至少5小时；若预算少1元则不够。 No timing, real user, native, independent or spreadsheet UI claim. Baseline deliberately assumes full refill, not strong editable spreadsheet. Counterexample: stale YES after cash750 or final capacity revision; midpoint would falsely approve time. Next: compare editable spreadsheet incremental edits and refusal scope when only unrelated budget changes. NOT_ADMITTED, fee 0, quota UNKNOWN.
