# D_PF_GROUP_IDENTITY_STABILITY_V01
2026-12-21 UTC. NOT_ADMITTED. Synthetic public development mechanism only. Original synthetic identity labels, no private samples or training. Public contract blob d3c0e2c566be7be7fa7b2200244a0bf22702e919, main 5c72340f11930af54949be4b593030b5d42c6e51, frozen CG11 9b2695b698ad9a7ce69807cc0fb28f29a41bf28c, prior D HEAD cb27a9d6a32f605a664f6c6bc58e33b4ec574967. Method reference https://scikit-learn.org/stable/modules/cross_validation.html (consulted 2026-12-22 local; no copied code).
Expected by manual graph: R1/R2/R3 connected transitively, P1/P2 parallel, F1 isolated; reversal and exact duplicate invariant; bad split two leaking components, good split zero; deleting R2 splits current graph but frozen group remains linked. No performance or real probability claim. Fields: sample_id, fact_id, expression_family_id, parallel_id, frozen_component_id. PF-R same cash fact and paraphrases, PF-P parallel schedules, PF-F feedback identity and revisions. Preserve frozen group after deletion for evaluation isolation; do not retain private content. Missing identity or conflicting duplicate IDs not handled; quarantine in future. No native, independent holdout, device or real-life tests. Global historical dedup incomplete. Zero new fees, quota unknown. Next: missing/conflicting identities and bridge additions after freeze; backup explicit restoration authorization.

```javascript
const rows=[["R1","cash1","f1","p1"],["R2","cash1","f2","p2"],["R3","cash2","f2","p3"],["P1","time1","f3","p4"],["P2","time2","f4","p4"],["F1","feedback1","f5","p5"]];
const expected=[["R1","R2","R3"],["P1","P2"],["F1"]];
function groups(rows){
 const seen=new Set(),out=[];
 for(const r of rows){if(seen.has(r[0]))continue;
 const q=[r],g=new Set([r[0]]);seen.add(r[0]);
 for(let i=0;i<q.length;i++)for(const s of rows)
 if(!g.has(s[0])&&s.slice(1).some((v,j)=>v===q[i][j+1])){
 g.add(s[0]);seen.add(s[0]);q.push(s);}
 out.push([...g].sort());}
 return out.sort((a,b)=>a[0].localeCompare(b[0]));}
const ref=expected.sort((a,b)=>a[0].localeCompare(b[0]));
const eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
const g=groups(rows);
const leak=(test)=>g.filter(c=>c.some(x=>test.includes(x))&&c.some(x=>!test.includes(x))).length;
const results={groups:g,reference:eq(g,ref),reverse:eq(groups([...rows].reverse()),ref),duplicate:eq(groups([...rows,rows[0]]),ref),badSplit:leak(["R1","P1"]),goodSplit:leak(["R1","R2","R3"]),withdrawFrozen: g.find(c=>c.includes("R1")).includes("R3"),withdrawRecomputed:groups(rows.filter(r=>r[0]!=="R2"))};
console.log(JSON.stringify(results));
```
Actual output (equivalent JS executed):
```json
{
  "groups": [
    [
      "F1"
    ],
    [
      "P1",
      "P2"
    ],
    [
      "R1",
      "R2",
      "R3"
    ]
  ],
  "reference": true,
  "reverse": true,
  "duplicate": true,
  "badSplit": 2,
  "goodSplit": 0,
  "withdrawFrozen": true,
  "withdrawRecomputed": [
    [
      "F1"
    ],
    [
      "P1",
      "P2"
    ],
    [
      "R1"
    ],
    [
      "R3"
    ]
  ]
}
```
