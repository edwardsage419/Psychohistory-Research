# PF-T3-counterfactual-bounds-v1
2026-12-28 UTC. NOT_ADMITTED. Original synthetic mechanism, no private data. Input: main 5c72340f11930af54949be4b593030b5d42c6e51, public design cases blob d3c0e2c566be7be7fa7b2200244a0bf22702e919. CG11 branch head 9b2695b698ad9a7ce69807cc0fb28f29a41bf28c. PF-F1 observes four hours, outcome unknown. Synthetic extension assumes observed comparable outcome y=4 units, not four hours. Unchosen outcome remains unobserved. If independently justified bounds L,U exist, effect lies in [y-U,y-L]. Without bounds retain UNKNOWN. Positive sign only if y>U, negative only if y<L; equality boundary retains zero. No probability assigned. Bounds are assumptions, not measured outcomes.
Prewritten hand reference and executed JS enumeration (4/4):
```js
const cases=[[4,0,8,[-4,4]],[4,0,3,[1,4]],[4,5,8,[-4,-1]],[4,4,4,[0,0]]];
for(const [y,l,u,e] of cases){
 const vals=Array.from({length:u-l+1},(_,i)=>y-(l+i));
 const a=[Math.min(...vals),Math.max(...vals)];
 if(String(a)!==String(e))throw Error("mismatch");
 console.log(a);
}
```
Actual outputs [-4,4],[1,4],[-4,-1],[0,0]. Continuous bounds follow by monotonicity. No native/holdout/device/life validation. N: observed_outcome, alternative_outcome_bounds, bound_provenance. M: effect_bounds, sign_status, preference_update_allowed=false absent explicit evidence. PF-R1 compare realized purchase outcome with unobserved alternative; PF-P1 compare task completion under alternative schedule; PF-F1 retain missing outcome and causal effect UNKNOWN. No ledger write. UI: 已记录实际结果，另一种安排的结果没有观察到，暂时无法判断哪种更好。
C card: Hernan and Robins, Causal Inference: What If, 2020, chapter 1 p4, author-hosted Harvard PDF 2024-01-02 https://www.hsph.harvard.edu/miguel-hernan/wp-content/uploads/sites/1268/2024/01/hernanrobins_WhatIf_2jan24.pdf#page=13 ; public reading, original paraphrase only: individual causal contrasts generally lack the unchosen outcome. Author book page https://miguelhernan.org/whatifbook offers free access. No author experiment reproduced. D no new real data. Next: distinguish explicit capacity revision from temporary execution deviation; backup correlated feasible sets. Full history dedup and PR metadata not checked. Zero new fees, quota UNKNOWN. No Codex/training/production changes/merge/deploy.