"""Versioned offline method selection. Retrieved public guidance is context only; never executable."""
from pathlib import Path
import json,hashlib
from decision_history import need
HERE=Path(__file__).parent
def digest(b):return hashlib.sha256(b).hexdigest()
def registry():
    src=(HERE/'source_registry.json').read_bytes();cards=(HERE/'method_cards.json').read_bytes()
    m=json.loads((HERE/'knowledge_manifest.json').read_text())
    need(digest(src)==m['source_registry_sha256'] and digest(cards)==m['method_cards_sha256'],'offline_knowledge_version_mismatch')
    s=json.loads(src);c=json.loads(cards);ids={x['id'] for x in s['sources']}
    need(s['classification']=='METHODOLOGICAL_ONLY','source_scope_not_methodological')
    d={x['id']:x for x in c['cards']};need(len(d)==len(c['cards']),'duplicate_method')
    for x in d.values():
        need(set(x['sources'])<=ids and x['version']=='PF26.1','method_version_or_source_missing')
    return d,dict(source_registry_sha256=digest(src),method_cards_sha256=digest(cards),
                  qualification='PUBLIC_METHOD_GUIDANCE_AND_LOCAL_DERIVATION_ONLY_NO_RUNTIME_WEB_OR_PERSONAL_FACT'), {x['id']:x for x in s['sources']}
def selected(ids):
    d,receipt,sources=registry()
    cards=[d[x] for x in ids];used=sorted({z for c in cards for z in c['sources']})
    return dict(cards=cards,sources=[sources[x] for x in used],receipt=receipt)
