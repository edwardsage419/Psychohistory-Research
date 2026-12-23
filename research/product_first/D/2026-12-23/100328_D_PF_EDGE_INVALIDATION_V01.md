# D_PF_EDGE_INVALIDATION_V01
2026-12-23; v3.3; PARTIAL; NOT_ADMITTED. Original synthetic mechanism, inspired by BLS September 2026 ATUS guide p24 https://www.bls.gov/tus/atususersguide.pdf (no source text redistributed; license not independently checked). Prior multileg report bc0126db supplied labels directly. New actual edge switch and transitive cache invalidation, source withdrawal, irrelevant update and cycle. Values are synthetic minutes, null=UNKNOWN. Expected values declared before execution; independent fixed-point reference. PF-R linked budget inputs, PF-P task duration dependencies, PF-F source withdrawal audit. Interface source_id, dependency_id, dirty_ids, derived_value, UNKNOWN. Single-parent fixed node set only; no native, holdout, device or real-life evidence. Global dedup incomplete. Next: multiple parents and removed nodes; backup backlog. Cost 0; quota unknown. Main 5c72340f; frozen CG11 9b2695b6; prior D bc0126db.
```js
const states=[
[{a:10,b:20},{x:"a",y:"x",z:"y"},10],
[{a:10,b:20},{x:"b",y:"x",z:"y"},20],
[{a:99,b:20},{x:"b",y:"x",z:"y"},20],
[{a:99,b:null},{x:"b",y:"x",z:"y"},null],
[{a:99,b:null},{x:"a",y:"x",z:"y"},99],
[{a:99,b:null},{x:"a",y:"z",z:"y"},null]
];
let old={}, edges={}, cache={}, logs=[];
for(const [facts,next,expected] of states){
 const dirty=new Set([...new Set([...Object.keys(old),...Object.keys(facts)])].filter(k=>old[k]!==facts[k]));
 for(const k of Object.keys(next))if(edges[k]!==next[k])dirty.add(k);
 let size;do{size=dirty.size;for(const [k,v] of Object.entries(next))if(dirty.has(v))dirty.add(k)}while(size!==dirty.size);
 for(const k of dirty)delete cache[k];
 function resolve(k,seen=new Set()){if(k in facts)return facts[k];if(seen.has(k)||!(k in next))return null;if(k in cache)return cache[k];return cache[k]=resolve(next[k],new Set([...seen,k]));}
 const actual=resolve("z");
 // independent full fixed-point propagation, unresolved cycles remain null
 const full={...facts};for(let i=0;i<Object.keys(next).length;i++)for(const [k,v] of Object.entries(next))if(v in full)full[k]=full[v];
 const ref=full.z??null;
 logs.push({actual,ref,expected,dirty:[...dirty],pass:actual===ref&&ref===expected});
 old=facts;edges=next;
}
console.log(JSON.stringify(logs));
```
Actual output: [{"actual":10,"ref":10,"expected":10,"dirty":["a","b","x","y","z"],"pass":true},{"actual":20,"ref":20,"expected":20,"dirty":["x","y","z"],"pass":true},{"actual":20,"ref":20,"expected":20,"dirty":["a"],"pass":true},{"actual":null,"ref":null,"expected":null,"dirty":["b","x","y","z"],"pass":true},{"actual":99,"ref":99,"expected":99,"dirty":["x","y","z"],"pass":true},{"actual":null,"ref":null,"expected":null,"dirty":["y","z"],"pass":true}]
