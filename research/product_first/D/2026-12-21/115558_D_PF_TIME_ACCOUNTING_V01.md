# D_PF_TIME_ACCOUNTING_V01
2026-12-21 UTC. v3.3. NOT_ADMITTED.
Inputs: original synthetic minute intervals; no private data. Expected union lengths 120,120,60,60,0,0 and invalid reversed interval. Independent reference: minute occupancy set. Actual results match all seven controls. Cross-midnight uses absolute minute coordinates. Empty list means explicitly known empty, not missing data. Unknown endpoints must be rejected upstream. Union measures occupied clock time only, not task progress or feasibility of simultaneous work.
Public methodological source: BLS ATUS User Guide September 2026 https://www.bls.gov/tus/atususersguide.pdf and 2025 release June 25 2026 https://www.bls.gov/news.release/archives/atus_06252026.htm. Most secondary activities are not collected; diary day starts 04:00; aggregate categories include related travel. No source text redistributed; reuse license not independently verified.
```javascript
const cases=[[[0,60],[15,45],[60,120]],[[1380,1500],[1440,1470]],[[0,60],[0,60]],[[0,30],[60,90]],[],[[0,0]],[[60,0]]];
for(const a of cases){
 if(a.some(([s,e])=>e<s)){console.log("INVALID");continue}
 let end=-Infinity,total=0;
 for(const [s,e] of [...a].sort((a,b)=>a[0]-b[0])){
 total+=Math.max(0,e-Math.max(s,end));end=Math.max(end,e)}
 const ref=new Set(a.flatMap(([s,e])=>Array.from({length:e-s},(_,i)=>s+i))).size;
 console.log({a,total,ref})
}
```
PF-R: occupied_minutes; PF-P: remaining capacity conditional on known availability and task compatibility; PF-F: elapsed minutes distinct from activity credit. Proposed input absolute integer minute endpoints, timezone and observation ID; unknown remains UNKNOWN. No DST, task compatibility, or real diary validation. No native engine, holdout, device or real outcome tested. Next D3 source vintage/unit/missing values; backup group identity stability. New fee 0; quota unknown.
HEAD before write 25abb14f38e4efbfbba51c8fd1c0654953139dbe; main 5c72340f11930af54949be4b593030b5d42c6e51; fixed candidate 9b2695b698ad9a7ce69807cc0fb28f29a41bf28c. Target path returned 404.