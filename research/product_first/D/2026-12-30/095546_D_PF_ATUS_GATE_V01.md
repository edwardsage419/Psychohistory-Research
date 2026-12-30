# D_PF_ATUS_GATE_V01
Public development, NOT_ADMITTED. Prior frozen input: 085821_D_PF_ATUS_ROUNDING_V01.md blob 17d2291edef6b1acff1eaef9792d203e4bc67a1d. Seven previously transcribed rows reused, not new source records; row identity not independently reverified. BLS 2025 release 2026-06-25 https://www.bls.gov/news.release/atus.htm Table 4 suppression marker (4)- and distinct population/day scopes. Federal statistical facts only; raw source hash UNKNOWN. Consumers N/M/T. Expected 7 compatible, 9 controls pass, zero disagreements on 245 synthetic grid points. Gate rejects mismatched scope, preserves suppression, clamps physical ranges. Scope string is illustrative and must be populated from verified metadata, not inferred. Compatibility never authorizes personal budget insertion. Zero displayed participation does not imply observed zero. Independent reference uses floating interval products, tolerance 1e-10; not independent holdout.
```js
function run(){
const rows=[[44,85,517],[21,43,483],[20,65,311],[903,999,904],[56,361,155],[71,652,109],[303,396,765]];
const scope="2025|US15+|all-days|primary";
function gate(a,p,c,s=scope,t=scope){if(s!==t)return "SCOPE";if([a,p,c].some(x=>x===null||x==="(4)-"))return "UNKNOWN";if(![a,p,c].every(Number.isInteger)||a<0||a>2400||c<0||c>2400||p<0||p>1000)return "INVALID";let lo=(x)=>Math.max(0,2*x-1),hi=(x,m)=>Math.min(2*m,2*x+1);return lo(a)*2000<=hi(p,1000)*hi(c,2400)&&hi(a,2400)*2000>=lo(p)*lo(c)?"COMPATIBLE":"MISMATCH";}
function ref(a,p,c){let A=[Math.max(0,a-.5),Math.min(2400,a+.5)],P=[Math.max(0,p-.5)/1000,Math.min(1000,p+.5)/1000],C=[Math.max(0,c-.5),Math.min(2400,c+.5)];return A[0]<=P[1]*C[1]+1e-10&&A[1]+1e-10>=P[0]*C[0];}
const controls=[[ [null,85,517],"UNKNOWN"],[["(4)-",85,517],"UNKNOWN"],[[44,85,517,scope,"2025|employed|worked-days|primary"],"SCOPE"],[[44,85,311],"MISMATCH"],[[0,0,0],"COMPATIBLE"],[[0,1001,0],"INVALID"],[[0,0,-1],"INVALID"],[[2400,1000,2400],"COMPATIBLE"],[[0,0,2400],"COMPATIBLE"]];
let real=rows.filter(r=>gate(...r)==="COMPATIBLE").length,passed=controls.filter(([r,e])=>gate(...r)===e).length,n=0,diff=0;for(let a of [0,1,20,44,903,2399,2400])for(let p of [0,1,85,999,1000])for(let c of [0,1,311,517,904,2399,2400]){n++;if((gate(a,p,c)==="COMPATIBLE")!==ref(a,p,c))diff++;}
return {real,passed,n,diff};
}
console.log(run());
```
Actual result: {"real":7,"passed":9,"n":245,"diff":0}. Next: verify row identities against Table 1, then hierarchical aggregation gate. Cost 0, quota unknown.
