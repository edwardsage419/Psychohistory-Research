"""Generate narrow derivatives of frozen PF20 functions; no mutations to PF20."""
from pathlib import Path
import ast,difflib
here=Path(__file__).resolve().parent
prior=here.parent/'pf20'
def change(s,a,b):
    assert s.count(a)==1,(a,s.count(a))
    return s.replace(a,b,1)
def fn(name):
    p=(prior/'monthly.py').read_text();node=next(x for x in ast.parse(p).body if isinstance(x,ast.FunctionDef) and x.name==name)
    return ast.get_source_segment(p,node)+'\n'
src=(prior/'kernel20.py').read_text()
s=change(src,'def segment20(state,req,now,*,closing=False,retain_future=False,external_fn=None):','def segment21(state,req,now,*,closing=False,retain_future=False,external_fn=None,recorded_at):')
s=change(s,"    need(after==now.replace(second=0,microsecond=0) and before<=after and (before<after<=clock(old['through']) if closing else after<clock(old['through'])) and (after-before).total_seconds()%900==0,'fresh_grid_cutoff_required')","    need(closing and after==now.replace(second=0,microsecond=0) and before<after<=recorded_at and (after-before).total_seconds()%900==0,'retrospective_grid_cutoff_required')")
assert s.count('reported_at=utcstamp(after)')==3
s=s.replace('reported_at=utcstamp(after)','reported_at=utcstamp(recorded_at),effective_cutoff=utcstamp(after)')
# Generated closing-only entry. The dormant normal advance section remains exact.
run=fn('run20')
r=change(run,'def run20(s,req,now,*,closing=False,retain_future=False,external=None):','def run21(s,req,now,*,closing=False,retain_future=False,external=None,recorded_at):')
r=change(r,'segment20(w,req,now,closing=closing,retain_future=retain_future,external_fn=fn)','segment21(w,req,now,closing=closing,retain_future=retain_future,external_fn=fn,recorded_at=recorded_at)')
r=change(r,'external_apply(st,b,a,z,cash,settled,external)','external_apply21(st,b,a,z,cash,settled,external,recorded_at)')
shift=fn('shift20')
t=change(shift,'def shift20(s,req,now,snaps,*,month_close=False):','def shift21(s,req,now,snaps,*,month_close=False,recorded_at):')
t=change(t,"    need(cut==now.replace(second=0,microsecond=0) and clock(old['as_of'])<cut<=clock(old['through']),'rolling_cutoff_must_be_observed_without_gap')","    need(cut==now.replace(second=0,microsecond=0) and clock(old['as_of'])<cut<=recorded_at,'retrospective_cutoff_cannot_be_future_or_backward')")
t=change(t,"    need((cut==end==clock(old['through'])) if month_close else cut<end,'only_calendar_boundary_can_reset_month_caps')","    need((cut==end) if month_close else cut<end,'only_calendar_boundary_can_reset_month_caps')")
t=change(t,"run20(s,req['closing'],now,closing=True,retain_future=not month_close,external=req['external'])","run21(s,req['closing'],now,closing=True,retain_future=not month_close,external=req['external'],recorded_at=recorded_at)")
t=change(t,"    kind='MONTH_CLOSE20' if month_close else 'WINDOW_SHIFT20';h=hashval(req)","    kind='MONTH_CLOSE20' if month_close else 'WINDOW_SHIFT20';h=hashval(req)")
# Preserve the exact transition structure; separate receipt links retrospective provenance to the PF20 transitions.
(here/'kernel21.py').write_text(s+'\nfrom monthly import *\nfrom overdue import external_apply21\n\n'+r+'\n'+t)
(here/'kernel.diff').write_text(''.join(difflib.unified_diff((src+'\nfrom monthly import *\n\n'+run+'\n'+shift).splitlines(True),(s+'\nfrom monthly import *\nfrom overdue import external_apply21\n\n'+r+'\n'+t).splitlines(True),fromfile='PF20 kernel plus functions',tofile='PF21 derivative')))
