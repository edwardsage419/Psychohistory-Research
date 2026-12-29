"""Recheck imported project source files against fixed PF31 receipts."""
from pathlib import Path
from hashlib import sha1,sha256
from collections import Counter
import inspect,json,sys,os
from product32 import ActionHistory
from session32 import ActionSession
HERE=Path(__file__).resolve().parent
PF31=Path(os.environ.get('PF31_ROOT',str(HERE.parent/'pf31')))
def local(p):
    parts=p.parts;m=[i for i,x in enumerate(parts) if x.startswith('pf') and x[2:].isdigit()]
    return '/'.join(parts[m[0]:]) if m else None
def digest(p):
    b=p.read_bytes()
    return sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest(),sha256(b).hexdigest()
known={x['source']:x['blob'] for x in json.loads((PF31/'dependency_map.json').read_text())['modules']}
known.update({'pf31/'+x['name']:x['actual'] for x in json.loads((HERE/'pf31_receipt.json').read_text())['rows'] if x['match']})
rows=[]
for name,mod in sorted(list(sys.modules.items())):
    f=getattr(mod,'__file__',None)
    if not f:continue
    p=Path(f).resolve();loc=local(p)
    if not loc or not p.is_file() or p.suffix!='.py':continue
    blob,sh=digest(p);expected=known.get(loc)
    rows.append(dict(module=name,source=loc,blob=blob,sha256=sh,expected=expected,kind='NEW_CANDIDATE' if loc.startswith('pf32/') else 'MATCH_FIXED_SOURCE' if expected==blob else 'UNRESOLVED_OR_MISMATCH'))
methods={}
for cls,names in [(ActionHistory,'goal_action_draft goal_action_review goal_action_accept goal_action_status goal_action_cancel_review goal_action_settlement_draft goal_action_settlement_review advance_accept replan_review replan_accept goal_action_feedback_draft goal_action_feedback_review goal_action_feedback_accept plan_body replan_packet first_body delete_body'),(ActionSession,'start step dispatch public')]:
    methods[cls.__name__]=[dict(method=n,owner=next(c.__name__ for c in cls.__mro__ if n in c.__dict__),source=local(Path(inspect.getfile(getattr(cls,n))).resolve()),line=inspect.getsourcelines(getattr(cls,n))[1],signature=str(inspect.signature(getattr(cls,n)))) for n in names.split()]
out=dict(qualification='Import-time only, inherited fixed source matches, no full dynamic closure or app proof.',modules=rows,counts=dict(Counter(x['kind'] for x in rows)),methods=methods)
(HERE/'runtime_receipt.json').write_text(json.dumps(out,ensure_ascii=False,indent=2))
print(out['counts'])
assert all(x['kind']!='UNRESOLVED_OR_MISMATCH' for x in rows)
