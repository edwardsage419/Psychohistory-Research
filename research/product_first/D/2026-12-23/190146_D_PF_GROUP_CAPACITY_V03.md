# D_PF_GROUP_CAPACITY_V03
PARTIAL / NOT_ADMITTED. UTC 2026-12-23 19:01:46.
Source: main 5c72340f11930af54949be4b593030b5d42c6e51, PUBLIC_DEVELOPMENT_CASES.json blob d3c0e2c566be7be7fa7b2200244a0bf22702e919. Public synthetic design cases, not holdout; only original derived group counts reproduced. CG11 fixed 9b2695b698ad9a7ce69807cc0fb28f29a41bf28c. Prior D HEAD 37fd1043293f6a87613a66c950506ce8ff3a3f51.
Expected before execution: three groups of two turns each; 3/3 split impossible, 2/4 split has three valid choices. Independent reference: choose whole groups, coefficient of x^k in (1+x^2)^3. Actual JS exhaustive output count=[0,3], total=[20,15]. Negative control 20/20 balanced splits leak; positive control 3/15 two-turn splits preserve groups. PF-R/P/F consume fact_group_id and partition capacity; reject impossible balance rather than split a revision chain. Unknown identities remain UNKNOWN. No native/holdout/device/life validation. No new real microdata. Historical global dedup incomplete. Next: connected components with overlapping identity axes; backup official microdata acquisition. Cost 0, quota unknown.
```js
const count=[0,0],total=[0,0];
for(let m=0;m<64;m++){
 let a=Array.from({length:6},(_,i)=>(m>>i)&1),n=a.reduce((x,y)=>x+y,0),j=n===3?0:n===2?1:-1;
 if(j<0)continue;
 total[j]++;
 if(a[0]===a[1]&&a[2]===a[3]&&a[4]===a[5])count[j]++;
}
console.log({count,total});
if(count[0]!==0||count[1]!==3||total[0]!==20||total[1]!==15)throw Error("mismatch");
```
