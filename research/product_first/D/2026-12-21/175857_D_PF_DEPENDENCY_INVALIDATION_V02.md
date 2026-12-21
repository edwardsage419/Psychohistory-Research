# D_PF_DEPENDENCY_INVALIDATION_V02
2026-12-21 UTC. v3.3. NOT_ADMITTED.
Main 5c72340f11930af54949be4b593030b5d42c6e51; candidate 9b2695b698ad9a7ce69807cc0fb28f29a41bf28c; D parent c25550d1fe21ad9020d5b0030a78ba648f76b19b. D README verified. Public design cases blob d3c0e2c566be7be7fa7b2200244a0bf22702e919; derived numeric facts only, original synthetic code, no private data or holdout. No claim of repository-wide license. BLS schedule checked https://www.bls.gov/productivity/schedule-releases.htm : next preliminary 2027-02-04, revised 2027-03-04; no new real observations.
Expected before execution: cash revision 250 -> gap 0; withdrawal -> unknown; capacity 8 -> gap 4; observed 5 -> delta -1; frozen baseline always (100,2,-2). Cycle terminates with a,b,c; failed recomputation retains old value marked STALE. Independent reference is direct arithmetic and explicit sets.
```javascript
const base={price:350,capacity:10,observed:4};
function solve(s){return {cash:s.price===null?null:Math.max(0,300+450+s.price-1000),time:Math.max(0,12-s.capacity),feedback:s.observed-6}}
const frozen=Object.freeze({...base});
const cases=[["price",250],["price",null],["capacity",8],["observed",5]];
const expected=[[0,2,-2],[null,2,-2],[100,4,-2],[100,2,-1]];
const results=cases.map(([k,v],i)=>{const current=solve({...base,[k]:v});return {case:k,value:v,current,frozen:solve(frozen),pass:JSON.stringify(Object.values(current))===JSON.stringify(expected[i])&&solve(frozen).cash===100&&solve(frozen).time===2&&solve(frozen).feedback===-2}});
const edges=[["a","b"],["b","a"],["b","c"]];
function affected(seed){const seen=new Set([seed]);const q=[seed];while(q.length){const a=q.shift();for(const [x,y] of edges)if(x===a&&!seen.has(y)){seen.add(y);q.push(y)}}return [...seen].sort()}
const cycle=affected("a");
let committed={...base};let status="VALID";try{const staged={...committed,price:250};status="STALE";throw Error("synthetic failure");committed=staged}catch(e){}
const rollback={committed,status,pass:committed.price===350&&status==="STALE"};
console.log(JSON.stringify({results,cycle,cyclePass:cycle.join(",")==="a,b,c",rollback}));
```
Actual JS execution: four current tuples equal expected, frozen tuples all (100,2,-2), cycle a,b,c, rollback price350 status STALE. 6/6 scenario checks. Archived code removes unused case metadata from executed version, no change to calculation. PF-R cash gap excludes unreceived refund; PF-P retains mandatory tasks; PF-F observed delta only, outcome UNKNOWN, no save. Interface current result, frozen result, status, affected IDs; null UNKNOWN. Cycle reachability only, no cyclic solver; rollback is simulated, no database atomicity claim; shallow freeze only scalar values; withdrawal represented as null, no provenance ledger. Feedback correction is original synthetic extension, not official followup. No new real data, native/holdout/device/life effect NOT_RUN. Historical D3 816 archive not re-read; global dedup unverified. Next D4 source switching and identity stability backup. No production edits, training, merge, deployment or Codex. Added cost 0; usage unknown.
