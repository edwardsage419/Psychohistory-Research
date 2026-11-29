# Window occupancy and fixed commitment schedule

2026-11-29. Manual research, bounded synthetic candidate. Starting main 186ad5de000e0dcd42087970b83b0035273a6b43; v3.2 blob 7cee2ec8e740ef3b89c0b5d4b2fc7336fac19b85; sync policy blob 26c4d946e48f01858fb8e8c2cb06e4f7ba91bf05. Checked 20 recent commits, 18 open PR summaries, draft PR66 description, previous joint-resource-goal-frontier and two fixed-history studies (05563bc3, ee092965). Earlier work uses one action per period and deadlines; this study adds multi-slot contiguous tasks, release times and fixed occupied slots. Unique handoff and full repository dedup not verified. PR66 reports public revision chain still 0/10; no native rerun. No production changes.

## Contract and proof

Five discrete time slots [0,5), three optional prospective jobs, each with an inclusive release r, exclusive deadline e, contiguous positive integer duration d, fixed nonnegative cash c, and its own goal bit. A qualified fixed occupancy mask represents non-negotiable future appointments, not editable tasks or past spending. Cash cap is net available for prospective jobs; fixed occupancy is not a debit. Query asks whether a schedule covers goal mask G within cash cap B. No soft personal utility, probabilities, uncertain durations, precedence, multi-person calendars, cash-flow timing, real data or automatic action.

Process jobs in fixed order. Each partial state contains exact occupied-slot mask (including fixed appointments), achieved goals, accumulated cash and witness starts. For identical mask and goals keep minimum cash. Every remaining job sees identical free slots and goal state, and identical additional costs for identical choices; replacing the more expensive prefix preserves every feasible continuation. Induction proves existential feasibility for all upper cash caps and required goal masks. This does not preserve all distinct schedules or individual schedule preferences; different masks cannot be conflated solely because popcount matches. In this grid cash is constant for each chosen goal set, so compression is duplicate-state elimination. Time quantization, actual commitments, evidence completeness, revision and permission remain host qualifications. Unknown commitments must not silently become free slots. An appointment change requires new occupancy and requalification. Worst-case state count exponential in horizon and goal count.

Reference enumerates all skip/start triples independently using sets of slots. Candidate and uncompressed incremental enumerator compared to oracle on all queries. Each returned witness validated independently by start, window, overlap, cost and goal checks. Weak comparator checks only each individual window length, aggregate available slot count and cash; ignores actual placement. Another weak comparator discards fixed occupancy entirely. These are intentionally weak research baselines, not observed product defects.

## Actual execution

2,048 models: four windows independently for three jobs, eight duration assignments, four fixed occupancy masks. Seven nonempty goal masks and six cash caps give 86,016 queries. All 86,016 classifications agree with both reference and unpruned candidate; 36,986 feasible, all returned witnesses checked. Aggregate-time weak false passes 12,038 and false rejects 0; ignoring fixed commitments false passes 12,794. Counts may overlap. Total terminal states 33,224 uncompressed and 28,132 compressed (15.3263% fewer); peak rows 136 across both solvers, including unpruned intermediate states and no-fixed baseline. No runtime or RSS measurement. First weak false pass: all three jobs have window [0,3), duration 1 and respective cash 1,2,3; fixed mask 2 occupies slot 1, all goals required, cash cap 6. Four free slots globally, but only two available inside the common window; impossible. Model family and grid author-selected, public synthetic development evidence, not independent holdout or real-world prevalence.

## Reproducer

Standard JavaScript; executed in tool runtime. Run with Node.

```js
function run(){
const s={models:0,queries:0,exactMatches:0,feasible:0,weakFalsePass:0,weakFalseReject:0,ignoreCommitmentFalsePass:0,compressedRows:0,unprunedRows:0,peakRows:0,witnessChecks:0,example:null};
const overlap=(a,b)=>(a&b)!==0;
const eq=(x,y)=>x===y;
function solve(jobs,fixed,prune){
 let rows=[{used:fixed,c:0,g:0,w:[]}];
 for(let i=0;i<jobs.length;i++){
  let j=jobs[i],next=[];
  for(const r of rows){
   next.push({...r,w:r.w.concat(-1)});
   for(let a=j.r;a+j.d<=j.e;a++){
    const mask=((1<<j.d)-1)<<a;
    if(!overlap(mask,r.used))next.push({used:r.used|mask,c:r.c+j.c,g:r.g|(1<<i),w:r.w.concat(a)});
   }
  }
  if(prune){let keep=new Map();for(const r of next){const k=r.g+":"+r.used;const old=keep.get(k);if(!old||r.c<old.c)keep.set(k,r)}rows=[...keep.values()]}else rows=next;
  s.peakRows=Math.max(s.peakRows,rows.length);
 }
 return rows;
}
function oracle(jobs,fixed){
 let out=[];for(let n=0;n<7**3;n++){
  const a=Array.from({length:3},(_,i)=>Math.floor(n/7**i)%7-1),used=new Set(Array.from({length:5},(_,i)=>i).filter(i=>fixed&(1<<i)));let ok=true,c=0,g=0;
  for(let i=0;i<3;i++){let j=jobs[i];if(a[i]===-1)continue;if(a[i]<j.r||a[i]+j.d>j.e){ok=false;break}for(let t=a[i];t<a[i]+j.d;t++){if(used.has(t))ok=false;used.add(t)}c+=j.c;g|=1<<i}
  if(ok)out.push({c,g});
 }
 return out;
}
function verify(row,jobs,fixed,B,G){
 const used=new Set(Array.from({length:5},(_,i)=>i).filter(i=>fixed&(1<<i)));let c=0,g=0;
 for(let i=0;i<3;i++){const a=row.w[i],j=jobs[i];if(a===-1)continue;if(a<j.r||a+j.d>j.e)throw Error("window");for(let t=a;t<a+j.d;t++){if(used.has(t))throw Error("overlap");used.add(t)}c+=j.c;g|=1<<i}
 if(c!==row.c||g!==row.g||c>B||(g&G)!==G)throw Error("invalid witness");
}
const windows=[[0,3],[1,4],[2,5],[0,5]];
for(const x of windows)for(const y of windows)for(const z of windows)for(let d=0;d<8;d++)for(const fixed of [0,2,4,10]){
 const jobs=[x,y,z].map(([r,e],i)=>({r,e,d:1+((d>>i)&1),c:i+1}));
 const a=solve(jobs,fixed,true),b=solve(jobs,fixed,false),ref=oracle(jobs,fixed),free=solve(jobs,0,true);
 s.models++;s.compressedRows+=a.length;s.unprunedRows+=b.length;
 for(const G of [1,2,4,3,5,6,7])for(let B=1;B<=6;B++){
  s.queries++;const found=a.find(v=>(v.g&G)===G&&v.c<=B),expected=ref.some(v=>(v.g&G)===G&&v.c<=B);
  if(!eq(!!found,expected)||b.some(v=>(v.g&G)===G&&v.c<=B)!==expected)throw Error("match");
  s.exactMatches++;if(found){s.feasible++;verify(found,jobs,fixed,B,G);s.witnessChecks++}
  const required=jobs.filter((j,i)=>G&(1<<i));const weak=required.every(j=>j.e-j.r>=j.d)&&required.reduce((v,j)=>v+j.d,0)<=5-[0,1,2,3,4].filter(i=>fixed&(1<<i)).length&&required.reduce((v,j)=>v+j.c,0)<=B;
  if(weak&&!expected){s.weakFalsePass++;if(!s.example)s.example={jobs,fixed,G,B}}
  if(!weak&&expected)s.weakFalseReject++;
  if(!expected&&free.some(v=>(v.g&G)===G&&v.c<=B))s.ignoreCommitmentFalsePass++;
 }
}
return s;
}
console.log(JSON.stringify(run(),null,2));
```

## Integration candidate

Connect a versioned qualified snapshot of occupancy, goals, resources and provenance to existing joint-resource frontier. Report an explicit feasible schedule witness or a bounded infeasibility result only for fully qualified inputs and supported method. A missing release/deadline or uncertain commitment needs conditional output or a targeted question if material. Next research: alternative modes with variable duration/cost, precedence and temporal cash-flow, avoiding redundant fixed-history experiments. No scientific admission, real usage claim, training, merge, deployment, CI run, or new expense.
