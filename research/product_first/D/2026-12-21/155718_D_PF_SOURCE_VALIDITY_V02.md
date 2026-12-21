# D_PF_SOURCE_VALIDITY_V02
2026-12-21 UTC. v3.3. NOT_ADMITTED. Synthetic mechanism only. Expected status and value fixed in cases below. Actual 7/7. Compatible units, same version conflict, stale arrival, missing and zero distinguished. Conflict preserves old value for audit only; caller must block use. No dependency invalidation or snapshot replay tested. PF-R price version, PF-P time capacity, PF-F observation version consumers. Official context https://www.bls.gov/productivity/schedule-releases.htm and https://www.bls.gov/news.release/archives/prod2_12082026.htm (no new real records, no source text copied). Main 5c72340f11930af54949be4b593030b5d42c6e51; candidate 9b2695b698ad9a7ce69807cc0fb28f29a41bf28c; parent fb00fc0126abf692e85350a37d244a628bb7328e. Next dependency invalidation and immutable snapshots; backup identity stability. Cost 0, quota unknown.

```javascript
const cases=[[[1,60,"min"],[2,2,"h"],"OK",120],[[2,120,"min"],[1,1,"h"],"STALE",120],[[2,120,"min"],[2,2,"h"],"SAME",120],[[2,120,"min"],[2,3,"h"],"CONFLICT",120],[[2,120,"min"],[3,null,"h"],"UNKNOWN",null],[[2,120,"min"],[3,0,"h"],"OK",0],[[2,120,"min"],[3,4,"kg"],"UNIT",120]];
const norm=([v,x,u])=>x===null?null:x*(u==="h"?60:1);
function step(a,b){let x=norm(a),y=norm(b);if(b[0]<a[0])return ["STALE",x];if(!["h","min"].includes(b[2]))return ["UNIT",x];if(b[0]===a[0])return [x===y?"SAME":"CONFLICT",x];return [y===null?"UNKNOWN":"OK",y]}
console.log(cases.map(([a,b,s,v])=>({got:step(a,b),pass:JSON.stringify(step(a,b))===JSON.stringify([s,v])})));
```
Actual outputs: OK 120; STALE 120; SAME 120; CONFLICT 120; UNKNOWN null; OK 0; UNIT 120. All pass. Limited to valid current record, finite integer inputs and single fact; no native, held-out or device testing.
