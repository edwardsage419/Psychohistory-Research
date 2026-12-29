# PF-T3-feedback-isolation-v1
2026-12-29 v3.3. Original synthetic public research, no external text or personal data. PF-F1 input blob d3c0e2c566be7be7fa7b2200244a0bf22702e919, main 5c72340f11930af54949be4b593030b5d42c6e51, CG11 9b2695b698ad9a7ce69807cc0fb28f29a41bf28c, T prior 693521629fc24faf5abe2cd90e66ddd8abdaf76c. Prior T2 report read, no repeat. ID search empty (index incomplete), target 404.
Separate plan, actual observation, hypothetical unchosen outcome and permission. Independent reference: planned 6 actual 4 gives -2; missing completion unknown, explicit zero gives 0/4=0, observed 8 gives 8/4=2 units/hour (descriptive only), hypothetical 12 cannot establish causal improvement, zero denominator undefined, missing actual time means unknown difference. Authorization flag is necessary but not sufficient for persistence; no writes to actual ledger. Baseline missing-as-zero falsely reports zero productivity; hypothetical-as-observed falsely identifies causal effect. Frozen expected tuples [time difference, descriptive rate, causal effect, authorization flag]. Actual six of six matched.
```js
const cases=[
["missing",6,4,null,null,false,[-2,null,null,false]],
["zero",6,4,0,null,true,[-2,0,null,true]],
["observed",6,4,8,null,true,[-2,2,null,true]],
["counterfactual",6,4,8,12,true,[-2,2,null,true]],
["zero denominator",6,0,8,null,true,[-6,null,null,true]],
["no observation",6,null,null,null,true,[null,null,null,true]]
];
function calc(p,t,y,cf,auth){return [t===null?null:t-p,t>0&&y!==null?y/t:null,null,auth]}
const out=cases.map(([id,p,t,y,cf,a,e])=>({id,actual:calc(p,t,y,cf,a),pass:JSON.stringify(calc(p,t,y,cf,a))===JSON.stringify(e)}));console.log(out);if(!out.every(x=>x.pass))throw Error("mismatch");
```
N: planned_quantity, observed_quantity, hypothetical_quantity, observation_scope, authorization. M: descriptive_delta, descriptive_rate, causal_effect UNKNOWN. T UI: 计划6小时，实际4小时，少2小时。没有完成量记录，暂时无法评价学习效率。 Only ask completion if user requests outcome/rate; do not require it for time comparison. PF-R distinguish planned vs paid, pending refunds; PF-P distinguish planned vs completed tasks; PF-F separate actual from hypothetical and consent. Rate assumes same scope, comparable units, valid nonnegative inputs; no causal identification, no native/holdout/device/real effect. Null means UNKNOWN, not zero. Next validate scope mismatch and revised observation provenance, backup joint conflict proof. NOT_ADMITTED; fee 0, quota UNKNOWN.