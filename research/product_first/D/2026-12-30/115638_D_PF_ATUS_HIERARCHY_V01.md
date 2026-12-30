# D_PF_ATUS_HIERARCHY_V01
Public development; NOT_ADMITTED. Parent HEAD 6354bd04aad83f11b41a1bf2f6c1fa36e0022a67. Source: BLS ATUS 2025 Table 1, June 25 2026, https://www.bls.gov/news.release/atus.t01.htm ; total columns, federal statistical facts, raw bytes hash UNKNOWN. All seven prior triples independently transcribed from current official table; no new survey observations. Table 1 major categories include associated travel, so do not add travel again without verified disjoint scope. Primary only; secondary activities excluded. Consumer N/M/T: reject duplicate and ancestor selections before summing population-average durations; never insert group averages into personal ledger. Path IDs are local illustrative mappings, not official lexicon codes. Sibling sums are partial, not exhaustive parent totals; education children sum 24.6 min versus parent 26.4 min. Expected 7 matching triples and 8 passing controls, frozen in script before execution. Baseline naive parent+class gives 39 min instead of parent 26.4. Scope must be verified externally; no arbitrary unverified paths allowed in production. No native or holdout evaluation.
```js
function run(){
const rows=[["education",44,85,517],["education/class",21,43,483],["education/homework",20,65,311],["care/sleep",903,999,904],["household/housework",56,361,155],["household/food",71,652,109],["work/working",303,396,765]];
const scope="ATUS2025|T1|total|primary|all-days";
function sum(rs){if(rs.some(r=>r.scope!==scope))return "SCOPE";if(rs.some(r=>r.v==null))return "UNKNOWN";if(rs.some(r=>!Number.isInteger(r.v)||r.v<0))return "INVALID";for(let i=0;i<rs.length;i++)for(let j=i+1;j<rs.length;j++){let a=rs[i].id,b=rs[j].id;if(a===b||a.startsWith(b+"/")||b.startsWith(a+"/"))return "OVERLAP";}return rs.reduce((s,r)=>s+r.v*0.6,0);}
const mk=(id,v,s=scope)=>({id,v,scope:s});
const cases=[[[mk("education",44),mk("education/class",21)],"OVERLAP"],[[mk("education/class",21),mk("education/homework",20)],24.6],[[mk("education",44),mk("education",44)],"OVERLAP"],[[mk("education",44),mk("work/working",303)],208.2],[[mk("education",44),mk("education/homework",20,"secondary")],"SCOPE"],[[mk("education",null)],"UNKNOWN"],[[mk("education",-1)],"INVALID"],[[mk("education",44)],26.4]];
const results=cases.map(([x,e])=>{let y=sum(x);return {expected:e,actual:y,pass:typeof e==="number"?Math.abs(e-y)<1e-9:e===y}});
const old=[[44,85,517],[21,43,483],[20,65,311],[903,999,904],[56,361,155],[71,652,109],[303,396,765]];
const matched=rows.filter((r,i)=>r.slice(1).every((v,j)=>v===old[i][j])).length;
return {matched,results,passed:results.filter(x=>x.pass).length};
}
console.log(run());
```
Actual output: {"matched":7,"results":[{"expected":"OVERLAP","actual":"OVERLAP","pass":true},{"expected":24.6,"actual":24.6,"pass":true},{"expected":"OVERLAP","actual":"OVERLAP","pass":true},{"expected":208.2,"actual":208.2,"pass":true},{"expected":"SCOPE","actual":"SCOPE","pass":true},{"expected":"UNKNOWN","actual":"UNKNOWN","pass":true},{"expected":"INVALID","actual":"INVALID","pass":true},{"expected":26.4,"actual":26.4,"pass":true}],"passed":8}
Next: verify official lexicon mapping and travel boundaries; fallback work flexibility source. Cost 0; quota unknown.
