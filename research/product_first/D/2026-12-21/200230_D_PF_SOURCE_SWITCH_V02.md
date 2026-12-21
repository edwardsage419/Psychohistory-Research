# D_PF_SOURCE_SWITCH_V02
v3.3; NOT_ADMITTED. Original synthetic development mechanism, no personal data, no independent holdout. Public source checked 2026-12-22: https://www.bls.gov/web/empsit/ces_cps_trends.htm ; reference periods differ and adjustments are imperfect. No source text redistributed. No new real observations. Prior V01 path 190233_D_PF_SOURCE_SWITCH_V01.md returned 404; global dedup incomplete. Fixed main 5c72340f11930af54949be4b593030b5d42c6e51, CG11 9b2695b698ad9a7ce69807cc0fb28f29a41bf28c, prewrite D c3f9d1327de4edf218c61a2190f0eec3de633999.
Expected outputs manually specified before execution: historical 1000, revised 900, withdrawal 900, conflict, all withdrawn unknown. Actual 5/5. Version order per source, ingestion cutoff, no cross-source version ranking. Negative control late obsolete bank version 700 ignored.
```javascript
const cases=[
["before revision",2,[],["OK",1000]],["after revision",4,[],["OK",900]],["withdraw latest source",4,["bank"],["OK",900]],["conflict",3,[],["CONFLICT",null]],["all withdrawn",4,["bank","manual"],["UNKNOWN",null]]];
const rows=[["bank",1,1,1000],["manual",1,3,900],["bank",2,4,900],["bank",0,4,700]];
function select(t,w){const m=new Map();for(const r of rows){if(r[2]>t||w.includes(r[0]))continue;if(!m.has(r[0])||m.get(r[0])[1]<r[1])m.set(r[0],r)}const v=[...new Set([...m.values()].map(r=>r[3]))];return v.length===1?["OK",v[0]]:v.length?["CONFLICT",null]:["UNKNOWN",null]}
for(const [name,t,w,e] of cases){const got=select(t,w);if(JSON.stringify(got)!==JSON.stringify(e))throw Error(name);console.log(name,got)}
```
PF-R balance source selection; PF-P capacity version selection; PF-F historical cutoff replay. Interface source_id, source_version, ingested_at, value, withdrawal set, status. Assumes compatible units and scope; same-version conflicting values, missing values, timestamped withdrawals, authority ranking, durable snapshots and dependency recalculation not covered. Next: timestamped withdrawals and equal-version conflicts; fallback group identity stability. Author native/device/real life NOT_RUN. No training, production edits, merge, deployment or Codex. Added cost 0; quota unknown.
