# Native polarity extraction to mathematical constraint: fragment-level reachability
2026-11-29. Baseline 3a060204c1380208933f6fe53758c4de68b6966a; PR63 fixed head 734686980b19da9291bdd08b67d4e2519c011acf; open PRs 63/62/61/60/59/54/52/51 checked. Companion native-obligation-coverage-repair-probe and native-interface-migration-audit. Governance carried forward. Direct git ls-remote actually failed DNS, GitHub connector source reads succeeded. No full clone or complete native application execution. Unique recent product handoff, cloud environment, full repository dedup remain unverified.

## Fixed-source reconstruction and actual execution
Python 3.13.5. Reconstructed these complete fragments, compared local character lengths and FNV1a32 against same remote source ranges (strip trailing whitespace). FNV is a transcription check, not a cryptographic proof of full module identity. Source blobs:
- decision_language.py c01217b6d6f4c2465ffc0959f3c0219e9638e052: 48–86 ca1a98f4; 117–194 739d31a5; 345–354 ee37bc70; 364–446 b6194079; 114 b894e3bf; 556 b8e05b5c; 571–588 ab67467a; 810–898 05bc3a6f.
- decision_semantics.py 8c6ea6914b5b6e4f01d70331ed5c75c0dc32221b: 9–31 906508d6; 44–51 cc94ee38; 70–89 c976177b; 32–33 2d7b0a69; 92–98 c745cc6b. Reused prior fragment fingerprint/occurrence/coverage/repair, length 3500 FNV a25fa2c8.
- decision_conversation_math.py 73557b6650b1a77727c968b114ddfd17c1f591bd: 11–59 2f55a26c; 127–133 e118de0.
- decision_feasibility.py 6181d6c578c7ef251e9708d0ffcf65e95d35f88f: 8–28 92c6fed4.
- decision_conversation.py 3d961454e971b9d505606e9b0156dcb280fd6587: 149–183 1696545c.
Read interpret lines 901–1076, in particular conditional and attribution gates before numerical extraction and raw obligation audit. Read decision_evidence.py constraints in preceding round. No complete interpret, native evidence ledger, build_state, _project, API/UI or publication executed; direct fragment calls use unconditional single-clause empty subject/focus/reference. All fixtures researcher-generated.

Actual commands: python v08_numeric_bridge_probe.py; python v08_native_polarity_obligation_probe.py. Output first:
{"canonical_claims":288,"canonical_interval_checks":1728,"reversed_candidate_directions":360,"reversed_interval_checks":2160,"false_pass":360,"false_reject":1080,"other_mismatch":0,"nonmandatory_or_unclear_strict_candidates":288,"negative_extraction_controls":15,"monthly_cost_projection_blocked":3,"numeric_qualification_controls":15}
Second:
{"unconfirmed_blocked":936,"control_clears_after_fixture_confirmation":288,"control_proposed_gate_checks":288,"reversed_clears_after_fixture_confirmation":360,"reversed_proposed_gate_checks":360,"unclear_clears_after_fixture_confirmation":288,"unclear_proposed_gate_checks":288}
Prior parser and obligation regression also rerun; results unchanged. Not new independent samples.

## Defect and scope
The extracted actual comparison function recognizes a bounded NEGATION vocabulary; unrecognized negative imperatives before 超过/低于 are classified as positive strict comparison. Actual _numeric_claims projects the reversed bound field, evidence_number passes the amount and unit, _operator returns reversed direction, and C028 check_constraint faithfully computes with that wrong contract. E.g. 预算不要超过3000元 becomes cost_min, >3000, rather than a proposed upper bound <=3000. 月薪不要低于3000元 becomes income_max, <3000. The raw obligation helper emits PROVISIONAL hard obligations with the erroneous candidate as match. Both blocking_obligations and blocking_constraints block when PROVISIONAL, and clear when the test explicitly supplies USER_CONFIRMED. This is an actual composed fragment path using ordinary text and a synthetic confirmation, not the previous artificial mismatched obligation injection. It is not proof of a reachable full native session or a user having confirmed an incorrect candidate. User confirmation remains a real protection.
Grid: four metrics (budget, monthly salary, weekly working hours, weekly attendance), three metric-specific thresholds, three numeral representations (Arabic, fullwidth, Chinese). Eight recognized comparison forms; ten negative imperative forms (five negative prefixes x two comparison verbs); eight ambiguous/modal forms (four prefixes x two verbs). Six closed integer-endpoint intervals per canonical/reversed form, including threshold equality and straddles. Reference enumerates integers, sufficient for these single linear predicates with integer boundaries. Negative imperative comparator assumes intended inclusive complement, but exact hard/soft strength still needs user confirmation. For unclear/modal group no hard intention asserted. False pass means CERTAIN_PASS vs reference CERTAIN_FAIL; false reject converse; other mismatch excludes these two categories. Counts are synthetic repeated variants, not probabilities, user incidents or independent holdout. Monthly cost with yuan/month is blocked rather than silently used as one-time yuan cost.
Recommended repair contract: compositional negation scope, modality, metric and comparison must be independently grounded; preserve raw expression and normalized typed relation separately. Unknown scope or non-hard modality must not be silently promoted. Confirm the human-readable relation and bind the exact current claim/obligation identity. Mathematical adapter consumes verified relation rather than re-inferring the comparator from source with same incomplete logic; guard mismatches. Retain strict vs inclusive controls and existing ledger checks. A proposed boolean gate in second probe uses a fixture-confirmed direction/hard flag; it rejects all 360 reversed and 288 unclear candidates and admits 288 controls. This is conditional contract, not a validated independent parser or production fix. Avoid simply expanding regex indefinitely. Next full native test should exercise actual interpret, ledger confirmation, state projection and result; include independent unseen paraphrases, conditions and attributions; check raw obligations and display before acceptance. Independent track keeps holdout separate. Candidate remains unadmitted.

## Reproducibility
Conversation artifact v08_native_polarity_research.zip, verified zip integrity; SHA256 d6e8d3f0520f9e7da420c15b3f7ddc306104996bc48694fa622117a81baebb53. Four files:
v08_numeric_bridge_fragments.py 3e14e18cad9f43d3a48c653208ba28e8571dd0c7ae2630f12a92065856142de6
v08_numeric_bridge_probe.py 4e6d5b81c2136d6612158b7ce1482f103bbf55178b8aafe243141eed87c08052
v08_native_polarity_obligation_probe.py ba9060d035e506c8eded921e66635ba884c25bf6791ef582b70f1d6785da7712
v08_obligation_probe.py 4092c3fbeb597f74a37c49c73835796f4ab8b35c9ad227f93fbe97aba22dc19e
Full archive retained as conversation attachment, not uploaded to repo; this report and exact source ranges permit reconstruction. Run both probes in extracted directory. Core test code (reproduction outline, not byte-identical archive):
```python
# import fragments from reconstructed file, and create interval inputs
from decimal import Decimal as D
from types import SimpleNamespace as NS
from v08_numeric_bridge_fragments import (
    _numeric_claims, _operator, evidence_number, check_constraint,
    _clause_obligations, blocking_obligations, blocking_constraints,
)
text = '预算不要超过3000元'
claims = _numeric_claims(text, '', text, '', '')
assert len(claims) == 1
x = claims[0]
assert x['field'] == 'cost_min' and _operator(x) == '>'
assert evidence_number(x) == D(3000)
obs = _clause_obligations(text, text, 0, '', '', None, claims, None, None)
assert len(obs) == 1 and obs[0]['status'] == 'PROVISIONAL'
c = dict(x, id='test', status='PROVISIONAL')
assert blocking_obligations([{'obligations': obs}], [c], []) == obs
assert blocking_constraints([c]) == [c]
c['status'] = 'USER_CONFIRMED' # synthetic confirmation, not real UI
assert not blocking_obligations([{'obligations': obs}], [c], [])
assert not blocking_constraints([c])
constraint = NS(source=text, operator=_operator(x), threshold=D(3000),
                unit='yuan', horizon='fixture')
value = NS(kind='fact', source='合成测量', lower=D(3001), upper=D(3001),
           unit='yuan', horizon='fixture')
assert check_constraint(constraint, value, 'fixture')[0] == 'CERTAIN_PASS'
```
No personal data, external AI, training, production changes, merge, deployment, additional costs or independent acceptance. No claim of fixing the candidate. Report only.
