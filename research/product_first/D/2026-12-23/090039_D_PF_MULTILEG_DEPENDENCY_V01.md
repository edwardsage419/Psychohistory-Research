# D_PF_MULTILEG_DEPENDENCY_V01
2026-12-23; v3.3; PARTIAL; NOT_ADMITTED.
Source: BLS 2024 ATUS coding rules p49 https://www.bls.gov/tus/coderules/tu2024coderules.pdf and September 2026 guide p25 https://www.bls.gov/tus/atususersguide.pdf. Original synthetic derived cases only; no source text redistributed; redistribution license not independently checked. Single destination shares purpose; separate stops split attribution. Explicit per-leg source labels supplied, no parser or general graph traversal tested. Expected vectors in code precede computation; independent full aggregation and fixed-final-purpose negative control. Units minutes; order study/work/shop/unknown. PF-R expense reclassification; PF-P time allocation; PF-F revision audit. Interface leg_id, source_activity_id, observed_minutes, derived_purpose. No real individual data, native, holdout or device validation. Global dedup incomplete. Next: actual edge identity changes and transitive invalidation; backup archive backlog. Cost 0; quota unknown. Main 5c72340f; frozen CG11 9b2695b6; branch prior c8072a4e.
```js
const cases=[
[["study","study","study"],[45,0,0,0]],
[["work","work","work"],[0,45,0,0]],
[[null,null,null],[0,0,0,45]],
[["shop","work","work"],[0,35,10,0]],
[["shop","study","study"],[35,0,10,0]]
];
const mins=[10,30,5], keys=["study","work","shop",null];
let cache=[null,null,null], totals=[0,0,0,45], pass=0, stale=0;
for(const [next,expected] of cases){
 for(let i=0;i<3;i++)if(cache[i]!==next[i]){
 totals[keys.indexOf(cache[i])]-=mins[i];
 totals[keys.indexOf(next[i])]+=mins[i];cache[i]=next[i];
 }
 const full=keys.map(k=>mins.filter((m,i)=>next[i]===k).reduce((a,b)=>a+b,0));
 const old=keys.map(k=>next[2]===k?45:0);
 const ok=JSON.stringify(totals)===JSON.stringify(expected)&&JSON.stringify(full)===JSON.stringify(expected);
 pass+=Number(ok);stale+=Number(JSON.stringify(old)!==JSON.stringify(expected));
 console.log(JSON.stringify({totals:[...totals],full,ok}));
}
console.log({pass,stale,total:cases.length});
```
Actual outputs: {"logs":[{"totals":[45,0,0,0],"full":[45,0,0,0],"ok":true},{"totals":[0,45,0,0],"full":[0,45,0,0],"ok":true},{"totals":[0,0,0,45],"full":[0,0,0,45],"ok":true},{"totals":[0,35,10,0],"full":[0,35,10,0],"ok":true},{"totals":[35,0,10,0],"full":[35,0,10,0],"ok":true}],"pass":5,"stale":2,"total":5}
