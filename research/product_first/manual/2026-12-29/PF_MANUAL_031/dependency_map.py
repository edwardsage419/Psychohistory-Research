"""Inspect actually imported runtime source and method ownership for migration.
This is an import-time inventory, not a complete dynamic native app dependency closure.
"""
from pathlib import Path
from hashlib import sha1,sha256
from collections import Counter
import inspect,json,sys,ast,os
from product31 import ProductWindowHistory
from session31 import ProductWindowSession

HERE=Path(__file__).resolve().parent
PF30=Path(os.environ.get('PF30_ROOT',str(HERE.parent/'pf30')))
def digest(p):
    b=p.read_bytes()
    return sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest(),sha256(b).hexdigest()
def local(p):
    # Source location across different restored roots, independent of absolute scratch path.
    parts=p.parts;matches=[i for i,x in enumerate(parts) if x.startswith('pf') and x[2:].isdigit()]
    return '/'.join(parts[matches[0]:]) if matches else None
known={}
r=json.loads((PF30/'source_verification.json').read_text())
for row in r['manual_rows']:
    p=Path(row['path']);n=int(p.parent.name.split('_')[-1]);known[f'pf{n}/{p.name}']=row['expected']
for row in r['native_rows']:known['pf4/repo/'+row['path']]=row['expected']
for row in json.loads((PF30/'artifact_manifest.json').read_text())['files']:known['pf30/'+row['name']]=row['blob']
for row in json.loads((HERE/'early_receipt.json').read_text()):known[f"pf{row['n']}/work/{row['filename']}"]=row['blob']
rows=[]
for name,mod in sorted(list(sys.modules.items())):
    f=getattr(mod,'__file__',None)
    if not f:continue
    p=Path(f).resolve();loc=local(p)
    if not loc or not p.is_file() or p.suffix!='.py':continue
    blob,sh=digest(p);expected=known.get(loc);kind='NEW_CANDIDATE' if loc.startswith('pf31/') else 'MATCH_FIXED_SOURCE' if expected==blob else 'UNRESOLVED_OR_MISMATCH'
    imports=[]
    for n in ast.walk(ast.parse(p.read_text())):
        if isinstance(n,ast.Import):imports.extend(a.name for a in n.names)
        elif isinstance(n,ast.ImportFrom):imports.append('.'*n.level+(n.module or ''))
    rows.append(dict(module=name,source=loc,blob=blob,sha256=sh,expected=expected,kind=kind,
                     declared_imports=sorted(set(imports))))
methods={}
for cls,names in [(ProductWindowHistory,'''ask month_review month_accept advance_review advance_accept portfolio_review portfolio_accept replan_review replan_accept date_context dated_trial workspace_trial plan_compare plan_review plan_accept goal_progress first_stage current_stage_trial outcome_review outcome_accept goal_export goal_delete_review goal_delete_accept retro_review retro_accept retro_summary retro_export life_review life_accept saved_goal_risk coordination_draft coordination_compare coordination_stage_trial outcome_prefill_review reconciliation_review reconciliation_accept resource_envelope live_reconciliation_review live_reconciliation_accept live_coordination_compare decision_home home_goal home_feedback live_intake live_intake_confirm live_intake_native'''),
                  (ProductWindowSession,'start step direct public dispatch revalidate_view run31')]:
    entries=[]
    for name in names.split():
        f=getattr(cls,name);owner=next(c for c in cls.__mro__ if name in c.__dict__)
        entries.append(dict(method=name,owner=owner.__name__,source=local(Path(inspect.getfile(f)).resolve()),line=inspect.getsourcelines(f)[1],signature=str(inspect.signature(f))))
    methods[cls.__name__]=entries
out=dict(qualification='import-time inventory; dynamic modules, optional APIs, full native runtime and device dependencies not proven',
    modules=rows,loaded_source_counts=dict(Counter(x['kind'] for x in rows)),method_owners=methods,
    inheritance={c.__name__:[x.__name__ for x in c.__mro__] for c in (ProductWindowHistory,ProductWindowSession)})
(HERE/'dependency_map.json').write_text(json.dumps(out,ensure_ascii=False,indent=2))
print(out['loaded_source_counts'],{k:len(v) for k,v in methods.items()})
assert all(x['kind']!='UNRESOLVED_OR_MISMATCH' for x in rows)
