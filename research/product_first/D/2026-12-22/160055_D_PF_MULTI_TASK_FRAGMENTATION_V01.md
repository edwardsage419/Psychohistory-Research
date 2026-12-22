# D_PF_MULTI_TASK_FRAGMENTATION_V01
2026-12-22 UTC. v3.3. NOT_ADMITTED. Original synthetic development mechanism, no external solver. Unit 10 minutes in six predeclared cases. Independent oracle enumerates integer start times; gaps absorb switching cost. Actual results [[true,true,true],[false,false,false],[true,true,true],[false,false,false],[true,true,true],[true,true,true]], exhaustive 3200, mismatches 0. Positive and negative controls included. PF-R joint budget/time gate; PF-P joint scheduling; PF-F conflict explanation. Inputs L,D,c positive integer durations and nonnegative switch cost; no precedence, deadlines, unknown durations or production validation. UNKNOWN for missing inputs outside domain. Public BLS ATUS 2025 release 2026-06-25 https://www.bls.gov/news.release/atus.htm: aggregate daily activity duration cannot establish contiguous availability. Educational activity population mean 0.44 h/day, participation 8.5% (https://www.bls.gov/charts/american-time-use/activity-by-sex.htm and https://www.bls.gov/charts/american-time-use/civ-pop-by-sex-and-day.htm); derived 26.4 minutes/day population mean, not personal capacity. Public facts only, no source text redistributed; license not independently verified. No personal records. Main 5c72340f11930af54949be4b593030b5d42c6e51, frozen CG11 9b2695b698ad9a7ce69807cc0fb28f29a41bf28c. Historical global dedup incomplete. No native, holdout, device or real-life evaluation. Cost 0, usage unknown. Next: deadlines and precedence; fallback historical archive recovery.
```javascript
function pack(L,D,c){
 const used=L.map(()=>0), count=L.map(()=>0);
 function go(i){if(i===D.length)return true;
 for(let j=0;j<L.length;j++){const x=D[i]+(count[j]?c:0);
 if(used[j]+x<=L[j]){used[j]+=x;count[j]++;
 if(go(i+1))return true;used[j]-=x;count[j]--;}}
 return false;}return go(0);}
function oracle(L,D,c){
 const starts=[];let base=0;
 for(let j=0;j<L.length;j++){starts.push([base,base+L[j]]);base+=L[j]+c+1;}
 const placed=[];
 function go(i){if(i===D.length)return true;
 for(const [a,b] of starts)for(let s=a;s+D[i]<=b;s++){
 if(placed.every(([u,v])=>s+D[i]+c<=u||v+c<=s)){
 placed.push([s,s+D[i]]);if(go(i+1))return true;placed.pop();}}
 return false;}return go(0);}
const cases=[[[9,9],[6,9],0,true],[[12,3],[6,9],0,false],[[9,6],[6,9],0,true],[[15],[6,9],1,false],[[16],[6,9],1,true],[[9,6],[6,9],1,true]];

console.log(cases.map(([l,d,c,e])=>[pack(l,d,c),oracle(l,d,c),e]));let n=0,bad=0;for(let a=1;a<=5;a++)for(let b=1;b<=5;b++)for(let x=1;x<=4;x++)for(let y=1;y<=4;y++)for(let z=1;z<=4;z++)for(let c=0;c<=1;c++){n++;if(pack([a,b],[x,y,z],c)!==oracle([a,b],[x,y,z],c))bad++;}console.log({n,bad});
```
