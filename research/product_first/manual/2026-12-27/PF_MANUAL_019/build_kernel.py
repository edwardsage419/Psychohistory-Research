"""Generate audited narrow adapters from frozen PF17/PF18 source, no external model."""
from pathlib import Path
import inspect,difflib
import segments,replan
p=Path(__file__).resolve().parent
def change(src,old,new):
    assert src.count(old)==1,old
    return src.replace(old,new)
orig=inspect.getsource(segments.advance);s=orig
s=change(s,'def advance(state,req,now):','def segment_kernel(state,req,now,*,closing=False,external_fn=None):')
s=change(s,"before<=after<clock(old['through'])","before<=after and (after==clock(old['through']) if closing else after<clock(old['through']))")
s=change(s,"    need(all(clock(x['at'])>after for x in old['due']) and all(clock(x['dispatch'])>after for x in old['transfers']),'elapsed_external_obligation_requires_reconciliation')","    if external_fn is None:need(all(clock(x['at'])>after for x in old['due']) and all(clock(x['dispatch'])>after for x in old['transfers']),'elapsed_external_obligation_requires_reconciliation')")
s=change(s,"    old_pay=set(l['payments']);pending=", "    external|=set(p.get('external19',{}).get('receipts',{}))\n    old_pay=set(l['payments']);pending=")
s=change(s,"    # A linked refund can only restore net spending after it arrives and the closing report reconciles.","    ext=external_fn(s,old,before,after,cash_events,settled) if external_fn else None\n    # A linked refund can only restore net spending after it arrives and the closing report reconciles.")
s=change(s,"    # A known unfinished task with elapsed schedule must explicitly report a new remainder or block.","""    if closing:
        # Carry coverage and explicit confirmation are validated by the atomic rollover caller.
        for row in p['bundles'].values():
            if row['status']=='HELD':
                row.setdefault('original_placements',deepcopy(row['placements']))
                for x in row['placements']:x['schedule_status']='UNSCHEDULED'
        cap=cap_result(rg)
        base=dict(caps=cap,closing_accounts=deepcopy(sup),changed=sorted(changed),cash_delta={a:balance[a]-opening[a] for a in balance},settled_pending_ids=sorted(settled),remaining_external=ext,request_hash=hashval(req),prior_basis_hash=hashval(old))
        return norm(s),norm(base)
    # A known unfinished task with elapsed schedule must explicitly report a new remainder or block.""")
s=change(s,"    b['receipts']=[x for x in b['receipts'] if x['id'] not in settled]","    if ext is not None:b.update({k:deepcopy(v) for k,v in ext['remaining'].items()})\n    b['receipts']=[x for x in b['receipts'] if x['id'] not in settled]")
orig_r=inspect.getsource(replan.replan_transition);r=change(orig_r,'def replan_transition(state,req,now,snaps,*,limit=NODE_LIMIT):','def replan_kernel(state,req,now,snaps,*,limit=NODE_LIMIT,edge_resolver=edge_set):');r=change(r,'rules,edges=edge_set(s,snaps)','rules,edges=edge_resolver(s,snaps)')
orig_i=inspect.getsource(replan.invalidate_after_advance);i=change(orig_i,'def invalidate_after_advance(s,now):','def invalidate_kernel(s,now,edge_resolver=edge_set):');i=change(i,'rules,edges=edge_set(s,snaps)','rules,edges=edge_resolver(s,snaps)')
out='"""PF19 derived kernels. See build_kernel.py and kernel.diff for exact narrow changes."""\nfrom replan import *\n\n'+s+'\n'+r+'\n'+i
(p/'kernel19.py').write_text(out)
diff=''.join(difflib.unified_diff((orig+'\n'+orig_r+'\n'+orig_i).splitlines(True),(s+'\n'+r+'\n'+i).splitlines(True),fromfile='PF17_advance_PF18_replan_invalidate',tofile='PF19_boundary_external_edge_adapters'))
(p/'kernel.diff').write_text(diff)
