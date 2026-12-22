# D_PF_CONCURRENT_RESOURCE_CAPACITY_V02
2026-12-22 UTC. v3.3. NOT_ADMITTED. Original synthetic development inputs, no private data. Main 5c72340f11930af54949be4b593030b5d42c6e51; frozen CG11 9b2695b698ad9a7ce69807cc0fb28f29a41bf28c; prior D HEAD 8c3c2d069096b0543697ba02f82a1667c47486ac. README checked, target 404. Global dedup incomplete.
Public source checked 2026-12-22: https://www.bls.gov/news.release/pdf/atus.pdf and https://www.bls.gov/news.release/atus.t10.htm (2025 annual averages, released June 2026). Table 10 weekend work-related secondary childcare estimate for women suppressed, not zero; preserve null and suppression reason. No microdata redistributed. No individual capacity inference.
Independent hand reference: dynamic drop exceeds capacity after t=2; device bottleneck at t=1; known overload dominates unknown; unknown demand and uncovered capacity remain unknown; predecessor ends after successor starts; adjacent intervals feasible; late task exceeds capacity outside old 90-minute window. Nonnegative demands, fixed schedule, two dimensions, disjoint capacity windows assumed. No scheduling search or invalid-input validation. PF-R: renewable resource check only, cash stock needs separate ledger; PF-P: fixed schedule feasibility; PF-F: preserve unknown coverage and violations. Interface tasks [start,end,[demand1,demand2]], caps same shape, deps predecessor/successor indices, output FAIL/UNKNOWN/OK.
Executable JS (actual 8/8):
```javascript
const cases=[
["dynamic drop",[[0,4,[1,0]]],[[0,2,[1,1]],[2,4,[0,1]]],[], "FAIL"],
["device bottleneck",[[0,3,[0,1]],[1,2,[0,1]]],[[0,3,[2,1]]],[],"FAIL"],
["unknown but definite overload",[[0,3,[2,null]]],[[0,3,[1,1]]],[],"FAIL"],
["unknown only",[[0,3,[null,1]]],[[0,3,[1,1]]],[],"UNKNOWN"],
["coverage gap",[[0,3,[1,1]]],[[0,2,[1,1]]],[],"UNKNOWN"],
["dependency violation",[[0,3,[1,0]],[2,4,[0,1]]],[[0,4,[1,1]]],[[0,1]],"FAIL"],
["boundary feasible",[[0,2,[1,1]],[2,4,[1,1]]],[[0,4,[1,1]]],[[0,1]],"OK"],
["late task",[[100,102,[2,0]]],[[100,102,[1,1]]],[],"FAIL"]
];
function check(tasks,caps,deps){let unknown=false;for(const [a,b] of deps)if(tasks[a][1]>tasks[b][0])return "FAIL";const pts=[...new Set([...tasks,...caps].flatMap(x=>x.slice(0,2)))].sort((a,b)=>a-b);for(const t of pts.slice(0,-1)){const active=tasks.filter(([s,e])=>s<=t&&t<e);if(!active.length)continue;const c=caps.find(([s,e])=>s<=t&&t<e);for(let k=0;k<2;k++){const v=active.map(x=>x[2][k]);const known=v.reduce((a,b)=>a+(b??0),0);if(c&&c[2][k]!=null&&known>c[2][k])return "FAIL";if(!c||c[2][k]==null||v.includes(null))unknown=true;}}return unknown?"UNKNOWN":"OK"}
const out=cases.map(([n,t,c,d,e])=>[n,check(t,c,d),e]);console.log(out);if(out.some(x=>x[1]!==x[2]))throw Error("mismatch");
```
Actual sequence FAIL FAIL FAIL UNKNOWN UNKNOWN FAIL OK FAIL. Synthetic mechanism only; native, holdout, device and life effects NOT_RUN. New fee 0, quota unknown. Next: partial allocation/refund ledger; backup: capacity interval validation and conflicting windows. No production changes.
