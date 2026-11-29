# Native obligation coverage and repair boundary probe
2026-11-29. Baseline c6bae0ed13fd0ec49acc496f9fe39c27e46480d6; PR63 open draft actual head 734686980b19da9291bdd08b67d4e2519c011acf; open PRs 63/62/61/60/59/54/52/51 checked. Earlier governance, integration proposal and parser probe reused. Read full decision_semantics.py blob 8c6ea6914b5b6e4f01d70331ed5c75c0dc32221b, decision_conversation.py 3d961454e971b9d505606e9b0156dcb280fd6587 lines 1–188, decision_evidence.py e50cb06065e3b1571aef9104bb6109ab1b522bba lines 56–109,140–218,244–314. Actual direct code execution limited to extracted functions, not complete native app.
## Execution provenance
Python 3.13.5. Previous native parser regression actually rerun: valid36 invalid324 wrong_role_grounded36 duplicates_grounded36 utf16_rejected18 byte_limit60 empty36 host_stale_rejected252 host_current_accepted36 late_disabled12. New script v08_obligation_probe.py SHA256 4092c3fbeb597f74a37c49c73835796f4ab8b35c9ad227f93fbe97aba22dc19e. Transcribed decision_semantics.py from def fingerprint through end, strip trailing whitespace: both connector and local fragment length 3500 characters, FNV1a32 a25fa2c8. This is a transcription check, not cryptographic full-module verification. Constants CONFIRMED, CLAIM_KEYS, CNY, MONTH copied from fixed source. Actual output:
{'confirmed': 27, 'noncurrent_blocks': 162, 'fingerprint_change_blocks': 162, 'same_fingerprint_covers_two': 27, 'superseded_covered': 27, 'conflict_chain_blocks': 27, 'conditional_fingerprint_collision': 27, 'unknown_condition_blocks': 27, 'proposed_truth_table': 32}
{'later_repair': 18, 'wrong_order_blocks': 36, 'relation_mismatch_blocks': 54, 'unconfirmed_option_blocks': 12}
## Interpretation and host contract
The six-field fingerprint excludes raw occurrence, condition, reference and operator as separate fields. Same textual and semantic fingerprint may intentionally deduplicate restatements. Artificially assigning two different obligations to one confirmed fingerprint can cover both at this helper boundary. A non-UNKNOWN conditional obligation with a wrongly matched unconditional fingerprint also clears here; explicitly UNKNOWN remains blocked. These injected inputs are not demonstrated reachable from native parser/ledger, no production defect or natural-language performance claim. ConversationHub also evaluates blocking_constraints; unsupported conditional claims are restricted, and EvidenceLedger validates earlier same-field/source correction links, explicit hard revision and strict comparator. The native draft_claims dedup includes metadata; public claims and active constraints add other protections. No execution of those modules this round. Proposed host relation identity should include raw turn, occurrence span and hash, semantic subject, unit/time/condition/operator, exact claim ID/version, correction link and confirmed alias/equivalence relation. A repeated statement may deliberately refer to same obligation; do not force repeated confirmation or double debit. Coverage of distinct obligations must not follow automatically from matching strings. The proposed truth table is merely algebraic equivalence, not a validated implementation.
Repair behavior: later confirmed restatement with explicit same comparison, same scope and expression may resolve missing period under current helper. Same turn/earlier restatement does not do so. Changed comparator, conditional guard, different expression, and unconfirmed named option block repair in fixtures. Preserve these behaviors in future native integration. Next test actual full ingress to determine reachability, compare fixed source and candidate with independent held-out language; no claim of open-language understanding.
## Reproduction
Use the pinned original decision_semantics.py (standard library only), import occurrence, blocking_obligations and CLAIM_KEYS, execute following tests. This reproduction omits the separate local fragment transcription and prior parser regression; it targets same new experiment.
```python
from decision_semantics import occurrence, blocking_obligations, CLAIM_KEYS
from itertools import product
from collections import Counter
counts=Counter()
def turn(*obs): return {'obligations':list(obs)}
for field,subject,value in product(['cost_max','income_min','rent_parking_max'],['','A','B'],['100','200','300']):
    src=f'{subject}{field}{value}元'
    claim=dict(id='c1',kind='constraint',field=field,subject=subject,value=value,unit='CNY',source=src,status='USER_CONFIRMED')
    ob=occurrence(src,0,field=field,subject=subject,hard=True,operator='<=',matches=[claim])
    assert blocking_obligations([turn(ob)],[claim],[])==[];counts['confirmed']+=1
    for status in ['PROVISIONAL','DISMISSED','CONFLICT','INCOMPARABLE','UNKNOWN','SUPERSEDED']:
        assert blocking_obligations([turn(ob)],[dict(claim,status=status)],[])==[ob];counts['noncurrent_blocks']+=1
    for key in CLAIM_KEYS:
        assert blocking_obligations([turn(ob)],[dict(claim,**{key:claim[key]+'x'})],[])==[ob];counts['fingerprint_change_blocks']+=1
    another=occurrence(src,10,field=field,subject=subject,hard=True,operator='<=',matches=[claim])
    assert another['id']!=ob['id']
    assert blocking_obligations([turn(ob),turn(another)],[claim],[])==[];counts['same_fingerprint_covers_two']+=1
    old=dict(claim,status='SUPERSEDED');new=dict(claim,id='c2',value='999',source='新条件999元',supersedes='c1')
    assert blocking_obligations([turn(ob)],[old,new],[])==[];counts['superseded_covered']+=1
    assert blocking_obligations([turn(ob)],[old,dict(new,status='CONFLICT')],[])==[ob];counts['conflict_chain_blocks']+=1
    cond=occurrence(src,10,field=field,subject=subject,hard=True,operator='<=',condition='only_if_X',matches=[claim])
    assert blocking_obligations([turn(ob),turn(cond)],[claim],[])==[];counts['conditional_fingerprint_collision']+=1
    unknown=occurrence(src,10,field=field,subject=subject,hard=True,operator='<=',condition='only_if_X',matches=[claim],reason='VERIFY_CONDITION')
    assert blocking_obligations([turn(ob),turn(unknown)],[claim],[])==[unknown];counts['unknown_condition_blocks']+=1
for same,alias,confirmed,current,relation in product([False,True],repeat=5):
    assert (confirmed and current and relation and (same or alias))==all([confirmed,current,relation,any([same,alias])])
    counts['proposed_truth_table']+=1
print(dict(counts))
count=Counter()
for value,subject,operator in product(['100','200','300'],['','A','B'],['<=','<']):
    field='rent_parking_max';expr=f'{subject}房租和停车合计{value}'
    claim=dict(id='current',kind='constraint',field=field,subject=subject,value=value,unit='CNY/month',source=expr+'元每月',status='USER_CONFIRMED')
    missing=occurrence(expr,0,field=field,subject=subject,hard=True,operator=operator,reason='VERIFY_PERIOD',repair=dict(claim,operator=operator))
    good=occurrence(claim['source'],0,field=field,subject=subject,hard=True,operator=operator,matches=[claim])
    options=[dict(label=subject,status='CONFIRMED')]
    assert blocking_obligations([turn(missing),turn(good)],[claim],options)==[];count['later_repair']+=1
    for turns in [[turn(good),turn(missing)],[turn(missing,good)]]:
        assert blocking_obligations(turns,[claim],options)==[missing];count['wrong_order_blocks']+=1
    for change in [dict(operator='>' if operator=='<' else '>='),dict(condition='if_X'),dict(source=claim['source']+'额外费用')]:
        assert missing in blocking_obligations([turn(missing),turn(dict(good,**change))],[claim],options);count['relation_mismatch_blocks']+=1
    if subject:
        assert missing in blocking_obligations([turn(missing),turn(good)],[claim],[dict(label=subject,status='PROVISIONAL')]);count['unconfirmed_option_blocks']+=1
print(dict(count))
```
Researcher chose all fixtures, no actual user, natural-language parser execution, independent acceptance, full native app, official Python3.12 environment, actual source qualification, or full repository dedup. Unique recent handoff and cloud environment not verified. No production modification, training, merge, deployment or added cost.