# M20261228_PF_FEEDBACK_OPPORTUNITY_24
v3.3; NOT_ADMITTED. Original publishable synthetic input, not independent holdout.
Expected before execution: [700,700,800,800]. Actual JS execution matched 4/4. Initial cash 1000; actual payment 300; hypothetical gain 500; actual refund 100; duplicate refund. Independent arithmetic: 1000-300=700; hypothetical delta excluded; 700+100=800; duplicate excluded. Counterfactual gain is not observed opportunity cost; realized opportunity cost UNKNOWN.
```js
const expected=[700,700,800,800];
let cash=1000, seen=new Set();
const events=[["a","actual",-300],["b","hypothesis",500],["c","actual",100],["c","actual",100]];
let out=events.map(([id,k,d])=>{if(k==="actual"&&!seen.has(id)){cash+=d;seen.add(id)}return cash});
console.log(out, out.every((v,i)=>v===expected[i]));
```
PF-R actual_cash; PF-P hypothetical_delta separately; PF-F event_id and evidence class. Negative control: mixing hypothetical gain produces 1300 final cash, overstated by 500. No evidence authentication, refund identity or authorization validation; no production integration. Main 5c72340f11930af54949be4b593030b5d42c6e51; candidate 9b2695b698ad9a7ce69807cc0fb28f29a41bf28c; branch prewrite 81ce27df69089a190f860f1d927a5c0cdda06097. Target path returned 404. Historical dedup incomplete. Next: joint cash/time repair with observed vs hypothetical scenario isolation. Backup: independent small enumeration. Native, holdout, device NOT_RUN; real outcomes UNKNOWN; added cost 0; quota UNKNOWN.