# D_PF_OBSERVATION_REVISION_GRAPH_V02
v3.3; 2026-12-23 UTC 06:55:27; PARTIAL; NOT_ADMITTED.
Input: original synthetic cases; source mapping BLS ATUS September 2026 guide p24 https://www.bls.gov/tus/atususersguide.pdf and 2024 coding rules p49 https://www.bls.gov/tus/coderules/tu2024coderules.pdf. Public facts only, no source text redistributed; redistribution license not independently checked. Ordinary outbound versus homebound dependency switch only, not complete ATUS coding.
Expected outputs fixed in cases before execution. Actual JS execution:
```js
const cases=[["study","work",false,"work"],["study","work",true,"study"],["study",null,false,"UNKNOWN"],[null,"work",true,"UNKNOWN"],["study","work",false,"work"]];
let pass=0,stale=0;
for(const [prev,next,home,expected] of cases){
 const deps=home?["prev"]:["next"];
 const data={prev,next};
 const local=data[deps[0]]??"UNKNOWN";
 const full=(home?prev:next)??"UNKNOWN";
 pass+=local===full&&full===expected;
 stale+=(next??"UNKNOWN")!==full;
}
console.log({pass,total:cases.length,stale});
```
Actual pass=5/5, stale fixed-next baseline=2/5. First and last inputs duplicate intentionally as return to outbound state; four unique inputs. Reference direct conditional, not independent holdout. No persistent graph or transitive traversal tested. Missing selected source stays UNKNOWN. PF-R source switching for budget, PF-P task purpose dependency, PF-F withdrawal and revision; proposed interface prev,next,home -> selected dependency and purpose. No new real observations, no native/device/life validation. Next: actual graph edge mutation and transitive invalidation vs full rebuild; backup prior archive backlog. Main 5c72340f11930af54949be4b593030b5d42c6e51; frozen candidate 9b2695b698ad9a7ce69807cc0fb28f29a41bf28c; D parent 0ac920c03e1f81fda5e83dae40b3a662509995ae. Global dedup not established. Cost 0; quota unknown. No training, Codex, production changes, merge or deployment.