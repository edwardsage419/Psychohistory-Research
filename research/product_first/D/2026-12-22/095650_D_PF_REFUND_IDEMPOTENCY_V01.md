# D_PF_REFUND_IDEMPOTENCY_V01
2026-12-22 UTC 09:56:50. v3.3. NOT_ADMITTED. Original synthetic fixtures, public archival authorized. Main 5c72340f11930af54949be4b593030b5d42c6e51; frozen candidate 9b2695b698ad9a7ce69807cc0fb28f29a41bf28c; D parent cbdaeb8c9ea169bd5322275835e0bb757d527221.
Public source checked 2026-12-22: https://docs.stripe.com/payments/alipay (asynchronous refund failure returns funds to merchant platform, not proof of consumer receipt); https://docs.stripe.com/api/events/retrieve (event identity distinct from business object). Original derived facts only, no source text redistributed. No actual consumer records. Reference: gross 1000 minus unique confirmed credits plus linked unique reversals. Missing parent UNKNOWN, conflicting identity or excess reversal BLOCK. Expected values manually specified before execution. Actual [1000,1000,800,900,"UNKNOWN","BLOCK","BLOCK","BLOCK","BLOCK",900,"BLOCK",600]; 12/12. PF-R confirmed net cash; PF-P budget release only after confirmed credit; PF-F evidence reconciliation. Interface rows(id,kind,amount,currency,account,ref), net or BLOCK/UNKNOWN. Assumes trusted bank evidence and single purchase/account; no authentication, cross-source identity resolution, persistent transactions, overflow aggregate checks or live tests. Notice ignored for cash calculation only. Global dedup incomplete. Native, holdout, device, life outcomes NOT_RUN. Next: conflicting capacity intervals; backup: refund evidence source namespace and aggregate overflow. Cost 0, quota unknown. No production edits.

Executable equivalent of actual JS computation (Node):
```js
function net(rows){
 const seen=new Map();
 for(const r of rows){
  if(r.kind==="notice")continue;
  if(!["credit","reverse"].includes(r.kind)||r.currency!=="USD"||r.account!=="bank"||!Number.isSafeInteger(r.amount)||r.amount<=0)return "BLOCK";
  const old=seen.get(r.id);
  const key=JSON.stringify([r.kind,r.amount,r.ref]);
  if(old&&old.key!==key)return "BLOCK";
  seen.set(r.id,{key,r});
 }
 let credit=0;const rev=new Map();
 for(const {r} of seen.values()){
  if(r.kind==="credit")credit+=r.amount;
  else rev.set(r.ref,(rev.get(r.ref)||0)+r.amount);
 }
 let reversed=0;
 for(const [id,n] of rev){
  const p=seen.get(id)?.r;
  if(!p)return "UNKNOWN";
  if(p.kind!=="credit"||n>p.amount)return "BLOCK";
  reversed+=n;
 }
 return credit-reversed>1000?"BLOCK":1000-credit+reversed;
}
const c={id:"c",kind:"credit",amount:200,currency:"USD",account:"bank"};
const v={...c,id:"v",kind:"reverse",ref:"c",amount:100};
const n={kind:"notice",status:"failed"};
const cases=[
 [[],1000],[[n],1000],[[c,c,n],800],[[v,c],900],
 [[v], "UNKNOWN"],[[c,{...c,amount:300}],"BLOCK"],
 [[c,{...v,amount:201}],"BLOCK"],[[c,{...c,id:"d",amount:900}],"BLOCK"],
 [[c,{...c,id:"d",currency:"EUR"}],"BLOCK"],
 [[c,v,v],900],[[c,{...v,id:"w",amount:200},v],"BLOCK"],
 [[c,{...c,id:"d"}],600]
];
const got=cases.map(([rows])=>net(rows));
const expected=cases.map(x=>x[1]);
if(JSON.stringify(got)!==JSON.stringify(expected))throw Error("mismatch");
console.log(JSON.stringify({got,expected,pass:got.length}));
```
