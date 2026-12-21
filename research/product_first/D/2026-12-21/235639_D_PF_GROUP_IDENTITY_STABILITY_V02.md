# D_PF_GROUP_IDENTITY_STABILITY_V02
NOT_ADMITTED. Original synthetic development mechanism; no private data, no training. Prior D HEAD 1ff5ebca325586b7971dba62a9ed9cb5f7278472, main 5c72340f11930af54949be4b593030b5d42c6e51, frozen CG11 9b2695b698ad9a7ce69807cc0fb28f29a41bf28c. Prior V01 read. Official source mapping: BLS ATUS September 2026 guide p40, https://www.bls.gov/tus/atususersguide.pdf#page=40 : case identity TUCASEID, activity identity composite TUCASEID/TUACTIVITY_N; group by case across derived views. Public documentation only, no raw redistribution or real microdata acquired. Expected arrays manually specified before execution. PF-R fact identity, PF-P parallel plans, PF-F revision identity. BLOCK prevents new evaluation claims, never moves frozen samples. Limitation: conflicting duplicate overwrites earlier edges; must block entire affected union or reject batch before evaluation; missing ID and historical frozen links require further work. Global dedup incomplete. Native/holdout/device/life NOT_RUN. New fees 0, quota unknown. Next: conflicting duplicate edge union and actual ATUS file linkage.
```javascript
function gate(rows){
 const ids=new Map(), bad=new Set();
 for(const r of rows){
  if(r.slice(1,4).some(v=>typeof v!=="string"||!v.trim()))bad.add(r[0]);
  if(ids.has(r[0])&&JSON.stringify(ids.get(r[0]))!==JSON.stringify(r))bad.add(r[0]);
  ids.set(r[0],r);
 }
 const a=[...ids.values()], seen=new Set(), out=[];
 for(const r of a){if(seen.has(r[0]))continue;
 const q=[r];seen.add(r[0]);
 for(let i=0;i<q.length;i++)for(const s of a)
 if(!seen.has(s[0])&&s.slice(1,4).some((v,j)=>v&&v===q[i][j+1])){seen.add(s[0]);q.push(s);}
 const splits=new Set(q.map(x=>x[4]).filter(Boolean));
 out.push([q.map(x=>x[0]).sort().join(","),q.some(x=>bad.has(x[0]))||splits.size>1?"BLOCK":splits.size===1?"PIN:"+[...splits][0]:"UNASSIGNED"]);
 }
 return out.sort((a,b)=>a[0].localeCompare(b[0]));
}
const a=["A","cash1","f1","p1","DEV"],b=["B","cash2","f2","p2","EVAL"],c=["C","cash1","f2","p3",null],d=["D","cash3",null,"p4",null],e=["E","cash1","f3","p5",null];
const cases=[
 [[a,b],[["A","PIN:DEV"],["B","PIN:EVAL"]]],
 [[a,b,c],[["A,B,C","BLOCK"]]],
 [[a,b,d],[["A","PIN:DEV"],["B","PIN:EVAL"],["D","BLOCK"]]],
 [[a,b,e],[["A,E","PIN:DEV"],["B","PIN:EVAL"]]],
 [[a,a,b],[["A","PIN:DEV"],["B","PIN:EVAL"]]],
 [[a,b,[...a.slice(0,3),"p9","DEV"]],[["A","BLOCK"],["B","PIN:EVAL"]]],
 [[c,b,a],[["A,B,C","BLOCK"]]]
];
const result=cases.map(([rows,expected])=>({got:gate(rows),expected,pass:JSON.stringify(gate(rows))===JSON.stringify(expected)}));
console.log(JSON.stringify(result));
```
Actual output:
[{"got":[["A","PIN:DEV"],["B","PIN:EVAL"]],"expected":[["A","PIN:DEV"],["B","PIN:EVAL"]],"pass":true},{"got":[["A,B,C","BLOCK"]],"expected":[["A,B,C","BLOCK"]],"pass":true},{"got":[["A","PIN:DEV"],["B","PIN:EVAL"],["D","BLOCK"]],"expected":[["A","PIN:DEV"],["B","PIN:EVAL"],["D","BLOCK"]],"pass":true},{"got":[["A,E","PIN:DEV"],["B","PIN:EVAL"]],"expected":[["A,E","PIN:DEV"],["B","PIN:EVAL"]],"pass":true},{"got":[["A","PIN:DEV"],["B","PIN:EVAL"]],"expected":[["A","PIN:DEV"],["B","PIN:EVAL"]],"pass":true},{"got":[["A","BLOCK"],["B","PIN:EVAL"]],"expected":[["A","BLOCK"],["B","PIN:EVAL"]],"pass":true},{"got":[["A,B,C","BLOCK"]],"expected":[["A,B,C","BLOCK"]],"pass":true}]
