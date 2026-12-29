# M20261229_PF_ROLLING_EXECUTION_30
v3.3; NOT_ADMITTED. Original synthetic data, public archival permitted. Frozen CG11 9b2695b698ad9a7ce69807cc0fb28f29a41bf28c; main observed 5c72340f11930af54949be4b593030b5d42c6e51.
Week 1 A already paid 500 and used 4h; initial 1000 less hard obligation 300 and A leaves observed cash 200. Week 2 remaining capacity 5h (synthetic assumption), B costs 400/3h, C 200/2h, both due week 2. Refund 500 only usable on settlement. Pre-run expectation recorded incompletely as settled B,BC; delayed C; unknown C. These are not complete sets; manual reference adds EMPTY and settled C. Full actual sets below.
```js
for(const kind of ["settled","delayed","unknown"]){
 const cash=200+(kind==="settled"?500:0),f=[];
 for(let m=0;m<4;m++){
 let c=0,h=0,s="";
 for(const [i,n,p,t] of [[0,"B",400,3],[1,"C",200,2]])if(m&(1<<i)){c+=p;h+=t;s+=n}
 if(c<=cash&&h<=5)f.push(s||"EMPTY");
 }
 console.log(kind,cash,f,Math.max(0,600-cash));
}
```
Actual: settled 700 [EMPTY,B,C,BC] deficit 0; delayed 200 [EMPTY,C] deficit 400; unknown 200 [EMPTY,C] deficit 400. 12 subset evaluations. Independent reference: B alone 400, C alone 200, BC 600 and 5h. A frozen outside candidate set; double debit would produce -300 before refund, erroneous 200 after settlement. Unknown settlement is not proof of nonpayment; conservative confirmed cash only. No real authorization or persistence tested. PF-R observed_cash, settlement_status; PF-P remaining_feasible_set, deficit; PF-F executed_task_ids, rolling_recompute. No native CG11, independent holdout, device or real outcome evidence. Historical dedup incomplete; exact new path checked 404. Next: authorized partial execution and residual obligations; backup: timing slack Pareto. Cost 0, quota UNKNOWN. No Codex/training/production edits/merge/deploy.
