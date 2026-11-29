# Native parser registry boundary and host migration probe
2026-11-29. Main 920f1c0be2178fa2a9c61eb64bca06cdb6e80877; PR #63 head 734686980b19da9291bdd08b67d4e2519c011acf. Read actual five latest automation run summaries: NLU no new research; independent review fixed source identities only; model track startup only; theory DNS failure and no alternative executed; data track latest result content unavailable. These are latest recorded runs, not a full historical workload audit. No automation settings changed. Direct git ls-remote failed DNS in local container; connector read succeeded. Governance and integration proposal carried forward from preceding round. Unique recent handoff and cloud environment not verified.
## Actual native execution
Full decision_parser_registry.py from fixed candidate was transcribed to v08_parser_registry_reference.py. Local git hash-object matched ba28b0cd86a873d294f05d7cf3b3b8c80c5ad3b8 exactly. SHA256 521ac6330b7162d6382e8b33c2cc8b98efec17b0e6d835843c5f87bb1666b744. Python 3.13.5, standard library. Executed v08_parser_boundary_probe.py SHA256 40b556fe056ebf49708a28f364bd524ec192a33c99b76155a19dd95905cb36d8. Output:
{'valid': 36, 'invalid': 324, 'wrong_role_grounded': 36, 'duplicates_grounded': 36, 'utf16_rejected': 18, 'byte_limit': 60, 'empty': 36, 'host_stale_rejected': 252, 'host_current_accepted': 36, 'late_disabled': 12}
Six hand-authored texts x six prefixes including supplementary Unicode, combining accents, newline. Parser callback returns developer-supplied candidates, not actual language understanding. The native registry accepts syntactically valid alternative labels, duplicates and empty lists under NONE authority. Host receipt currentness check is a separate synthetic wrapper, not native host. 12 actual thread experiments synchronize parser entry, disable registry key, release callback and join; in-flight call returns NONE candidate, later call omits disabled version. This follows snapshot behavior and is not a demonstrated production defect. No claims of native open-language accuracy, full app or supported Python3.12 execution.
## Actual source path
decision_conversation.py 3d961454e971b9d505606e9b0156dcb280fd6587 lines 293–339: v8 creates RawTurn, records alternative_parses separately; draft_claims uses reading["claims"], not extension outputs. Lines 664–700: returned view exposes semantic turns and blocking obligations, and optional descriptive partial analysis. decision_semantics.py 8c6ea6914b5b6e4f01d70331ed5c75c0dc32221b read in full; blocking_obligations tracks hard obligations via covered fingerprints and explicit correction chains. This round did not execute it or full ConversationHub. Proposed migration: keep extensions NONE, require host-grounded relation roles, complete obligations and per-turn candidate identity before explicit claim confirmation; do not turn anchor acceptance or repeated label into field qualification. A new parser activation generation is a proposed host field, not already implemented. Historical candidates may be retained as historical evidence but cannot issue new claims after invalidation. Maintain raw UTF-8 hash, scalar coordinates, parser identity, current config, scope and explicit confirmation. Future native tests must exercise real ingress, obligation checks, confirmation, mathematical projection, stale/duplicate output, publication and privacy under one authority. No competing ledger. 
## Reproduction
Retrieve unchanged reference from fixed PR head path platform/future_model/src/psychohistory/decision_parser_registry.py and save as v08_parser_registry_reference.py. Probe source follows; run with Python from same directory. Local copies retained in conversation; report includes test code, reference already in candidate. 
```python
"""Execute the pinned native registry; synthetic candidates, no language parser."""
from hashlib import sha256, sha1
from pathlib import Path
from threading import Thread, Event
from dataclasses import replace
from v08_parser_registry_reference import RawTurn, ParserSpec, ParserRegistry

p=Path(__file__).with_name('v08_parser_registry_reference.py').read_bytes()
assert sha1(f'blob {len(p)}\0'.encode()+p).hexdigest()=='ba28b0cd86a873d294f05d7cf3b3b8c80c5ad3b8'
texts=['房租不超过3000元','停车每月500元','我至少留2000元','朋友的预算是3000元','如果到账才付款','两项合计不超过5000元']
prefixes=['','😀','e\u0301','𠮷','\n','😀𠮷e\u0301']
spec=ParserSpec('probe','1.0.0','synthetic boundary tests',('anchor',))
counts=dict(valid=0,invalid=0,wrong_role_grounded=0,duplicates_grounded=0,utf16_rejected=0,byte_limit=0,empty=0,host_stale_rejected=0,host_current_accepted=0,late_disabled=0)
def run(raw,items):
    reg=ParserRegistry();reg.register(spec,lambda _:items);reg.enable(spec.key)
    x=reg.propose(raw)[0];assert x['authority']=='NONE';return x
for text in texts:
    for prefix in prefixes:
        raw=RawTurn(prefix+text,'s',1,0,1);i=len(prefix);j=len(raw.text)
        item=dict(source=text,start=i,end=j,kind='obligation')
        x=run(raw,[item]);assert x['status']=='NEEDS_CONFIRMATION' and len(x['candidates'])==1
        assert raw.describe()['raw_sha256']==sha256(raw.text.encode()).hexdigest();counts['valid']+=1
        for bad in [dict(item,start=True),dict(item,start=-1),dict(item,end=j+1),dict(item,source=text+'!'),dict(item,kind='BAD'),dict(item,authority='CONFIRMED'),dict(item,end=i),dict(item,start=float(i))]:
            assert run(raw,[bad])['status']=='INVALID_OUTPUT';counts['invalid']+=1
        assert run(raw,[dict(item,kind='income')])['status']=='NEEDS_CONFIRMATION';counts['wrong_role_grounded']+=1
        assert len(run(raw,[item,item])['candidates'])==2;counts['duplicates_grounded']+=1
        u=len(prefix.encode('utf-16-le'))//2
        if u!=i:
            assert run(raw,[dict(item,start=u,end=u+len(text))])['status']=='INVALID_OUTPUT';counts['utf16_rejected']+=1
        assert run(raw,[])['status']=='NEEDS_CONFIRMATION';counts['empty']+=1
        assert run(raw,[item]*97)['status']=='INVALID_OUTPUT';counts['invalid']+=1
        # Candidate receipt binds raw turn identity and exact parser configuration
        # in host-owned data; a new version requires fresh confirmation.
        receipt=(raw.describe(),spec.key,1,x)
        def current(candidate,turn,key,epoch):
            return candidate[0]==turn.describe() and candidate[1]==key and candidate[2]==epoch
        assert current(receipt,raw,spec.key,1);counts['host_current_accepted']+=1
        for turn,key,epoch in [(replace(raw,session_instance='t'),spec.key,1),(replace(raw,revision=2),spec.key,1),(replace(raw,turn_index=1),spec.key,1),(replace(raw,authority_generation=2),spec.key,1),(replace(raw,text=raw.text+'。'),spec.key,1),(raw,'probe@1.0.1',1),(raw,spec.key,2)]:
            assert not current(receipt,turn,key,epoch);counts['host_stale_rejected']+=1
for text in ['a','中','😀']:
    for limit in [1,3,4,8]:
        for n in [1,2,3,4,8]:
            reg=ParserRegistry();s=replace(spec,maximum_input_bytes=limit);called=[]
            reg.register(s,lambda raw:called.append(raw) or []);reg.enable(s.key)
            x=reg.propose(RawTurn(text*n,'s',1,0,1))[0]
            too_long=len((text*n).encode())>limit
            assert (x['status']=='INPUT_LIMIT')==too_long and bool(called)!=too_long
            counts['byte_limit']+=1
# Registry intentionally snapshots enabled parsers at propose start. Disable
# during a running parser; host must separately reject an obsolete publication.
for _ in range(12):
    entered=Event();release=Event();reg=ParserRegistry();results=[]
    def parser(raw):
        entered.set();assert release.wait(3);return [dict(source=raw.text,start=0,end=len(raw.text),kind='obligation')]
    reg.register(spec,parser);reg.enable(spec.key);raw=RawTurn('房租3000元','s',1,0,1)
    t=Thread(target=lambda:results.extend(reg.propose(raw)));t.start();assert entered.wait(3)
    reg.disable(spec.key);release.set();t.join(3);assert not t.is_alive()
    assert len(results)==1 and results[0]['authority']=='NONE' and not reg.propose(raw)
    counts['late_disabled']+=1
print(counts)
```
Researcher selected synthetic texts and controls. Not independent evaluation; no actual user, raw parser interpretation, real evidence, production change, training, merge, deployment or extra cost. Full dedup incomplete.
