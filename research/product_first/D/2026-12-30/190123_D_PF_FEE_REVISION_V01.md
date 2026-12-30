# D_PF_FEE_REVISION_V01
2026-12-30 UTC; public source-derived synthetic development only; NOT_ADMITTED.
Sources: US Department of State June 2026 https://adoption.state.gov/content/dam/tsg_aem/passports/documents/forms-fees/Passport_Fee_Chart_English_Accessible_July_2026.pdf and October 2026 https://travel.state.gov/content/dam/tsg_aem/passports/documents/forms-fees/Passport_Fees_OCT_2026.pdf ; current https://travel.state.gov/en/passports/apply/adults.html . Retrieved via indexed official text; raw bytes/hash UNKNOWN, effective dates UNKNOWN, explicit redistribution license UNKNOWN; only numerical facts and pointers retained, no source prose. Attribution US Department of State. N: distinguish book/card, first application, domestic address, optional delivery; M: integer USD cents, selected version not inferred from date; T: ask destination if delivery selected and unknown. PF-R budget revision, PF-P conditional service, PF-F no payment inferred. One scenario family across versions; keep together, not independent holdout. No personal records. Scope first-time adult book/card only; no other charges, renewal, or deadline guarantee. Expected outputs authored before execution. Baseline stale version yields 24836 instead of 25187; naive sum duplicates delivery and permits card delivery. No measured spreadsheet/user advantage.

Runnable JS:
```js
const cases=[["old","book",true,true,["application","facility","expedite","delivery"],24836],["new","book",true,true,["application","facility","expedite","delivery"],25187],["new","book",true,true,["application","facility","expedite"],22500],["new","card",true,true,["application","facility","delivery"],"INVALID"],["new","book",true,false,["application","facility","delivery"],"INVALID"],["new","book",true,null,["application","facility","delivery"],"UNKNOWN"],["new","book",true,true,["application","facility","delivery","delivery"],"DUPLICATE"],["unknown","book",true,true,["application","facility"],"UNKNOWN"],["new","book",true,true,["application"],"INVALID"]];
const solve=(row)=>{const [v,kind,first,dom,items]=row;if(!["old","new"].includes(v))return "UNKNOWN";if(new Set(items).size!==items.length)return "DUPLICATE";if(!items.includes("application")||first!==items.includes("facility"))return "INVALID";if(items.includes("delivery")){if(kind==="card"||dom===false)return "INVALID";if(dom===null)return "UNKNOWN"}const fees={application:kind==="book"?13000:3000,facility:3500,expedite:6000,delivery:v==="old"?2336:2687};return items.reduce((s,k)=>s+fees[k],0)};
console.log(JSON.stringify(cases.map(c=>({input:c.slice(0,5),expected:c[5],actual:solve(c),pass:solve(c)===c[5]})),null,2));
```
Actual output:
```json
[
  {
    "input": [
      "old",
      "book",
      true,
      true,
      [
        "application",
        "facility",
        "expedite",
        "delivery"
      ]
    ],
    "expected": 24836,
    "actual": 24836,
    "pass": true
  },
  {
    "input": [
      "new",
      "book",
      true,
      true,
      [
        "application",
        "facility",
        "expedite",
        "delivery"
      ]
    ],
    "expected": 25187,
    "actual": 25187,
    "pass": true
  },
  {
    "input": [
      "new",
      "book",
      true,
      true,
      [
        "application",
        "facility",
        "expedite"
      ]
    ],
    "expected": 22500,
    "actual": 22500,
    "pass": true
  },
  {
    "input": [
      "new",
      "card",
      true,
      true,
      [
        "application",
        "facility",
        "delivery"
      ]
    ],
    "expected": "INVALID",
    "actual": "INVALID",
    "pass": true
  },
  {
    "input": [
      "new",
      "book",
      true,
      false,
      [
        "application",
        "facility",
        "delivery"
      ]
    ],
    "expected": "INVALID",
    "actual": "INVALID",
    "pass": true
  },
  {
    "input": [
      "new",
      "book",
      true,
      null,
      [
        "application",
        "facility",
        "delivery"
      ]
    ],
    "expected": "UNKNOWN",
    "actual": "UNKNOWN",
    "pass": true
  },
  {
    "input": [
      "new",
      "book",
      true,
      true,
      [
        "application",
        "facility",
        "delivery",
        "delivery"
      ]
    ],
    "expected": "DUPLICATE",
    "actual": "DUPLICATE",
    "pass": true
  },
  {
    "input": [
      "unknown",
      "book",
      true,
      true,
      [
        "application",
        "facility"
      ]
    ],
    "expected": "UNKNOWN",
    "actual": "UNKNOWN",
    "pass": true
  },
  {
    "input": [
      "new",
      "book",
      true,
      true,
      [
        "application"
      ]
    ],
    "expected": "INVALID",
    "actual": "INVALID",
    "pass": true
  }
]
```
9/9 expected agreement; no independent evaluation. Prior HEAD 784c74663fd38718bbbd35797e23361acd36b8e7. Next: validate explicit version selection and payment identity across separate applications; backup calendar conflicts. Zero added fees; quota unknown.