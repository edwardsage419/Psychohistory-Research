# D_PF_DURATION_SCOPE_V01
2026-12-24 UTC. PARTIAL / NOT_ADMITTED. main 5c72340f11930af54949be4b593030b5d42c6e51; frozen candidate 9b2695b698ad9a7ce69807cc0fb28f29a41bf28c; D parent 5d6d901b7f41ca277da58c665167db792c95db91.
Source UD Chinese GSD r2.17 https://github.com/UniversalDependencies/UD_Chinese-GSD/blob/r2.17/zh_gsd-ud-train.conllu blob 9aec4ae103fb5b7218f637afd686caf3b587a8e6 lines 20830..21180. License CC BY-SA 4.0 https://universaldependencies.org/treebanks/zh_gsd/index.html. No raw text redistributed. Nine complete records 722..730, 281 tokens, 9/9 reconstructed Unicode codepoint spans and parallel IDs. Exclude 721 and 731 partial. Manual relevance 722 commitment, 723 qualitative complexity, 724 calendar duration versus labor effort; 3/9 relevant, 6/9 unrelated. 724 date year span [2,6), month numeral [7,8), start [36,38), duration marker [39,41), duration numeral [41,42). Calendar duration 3 months, labor hours UNKNOWN, exact start day UNKNOWN, completion UNKNOWN. 722 promise span [65,67), count numeral [74,75); completion UNKNOWN. PF-R cost UNKNOWN without rate/effort; PF-P calendar_duration_months separate from effort_hours; PF-F promised versus observed completion.
Synthetic controls, explicitly stipulated four workweeks per month (not calendar conversion). Expected null,48,0,null. Actual [{"v":null,"expected":null,"pass":true},{"v":48,"expected":48,"pass":true},{"v":0,"expected":0,"pass":true},{"v":null,"expected":null,"pass":true}]. Independent arithmetic 3*4*4=48, 3*4*0=0; missing input remains unknown.
```js
const cases=[[3,null,null],[3,4,48],[3,0,0],[null,4,null]];
for(const [months,weekly,expected] of cases){
 const v=months===null||weekly===null?null:months*4*weekly;
 if(v!==expected)throw Error("mismatch");
 console.log(v);
}
```
Span reproduction: split fetched lines on blank lines, select complete IDs 722..730; for each integer token row compare FORM against successive Array.from(text) slices; require final offset equals codepoint length. No author-native, holdout, device or real life validation. Global dedup not verified; next s731, prioritize D2 grouping. Zero added cost, quota unknown. No production changes.