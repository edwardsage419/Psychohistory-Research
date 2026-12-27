"""Derive a narrowly modified segment kernel from frozen PF19."""
import inspect,difflib
from pathlib import Path
import kernel19
p=Path(__file__).resolve().parent
orig=inspect.getsource(kernel19.segment_kernel);s=orig
def c(old,new):
    global s
    assert s.count(old)==1,old
    s=s.replace(old,new)
c('def segment_kernel(state,req,now,*,closing=False,external_fn=None):','def segment20(state,req,now,*,closing=False,retain_future=False,external_fn=None):')
c("(after==clock(old['through']) if closing else after<clock(old['through']))","(before<after<=clock(old['through']) if closing else after<clock(old['through']))")
c("                for x in row['placements']:x['schedule_status']='UNSCHEDULED'","                for x in row['placements']:\n                    if not retain_future or clock(x['start'])<after:x['schedule_status']='UNSCHEDULED'")
c("time_cap=max(0,cap['time_remaining'])","time_cap=min(10080,max(0,cap['time_remaining']))")
(p/'kernel20.py').write_text('"""PF20 derivative; see build_kernel.py and kernel.diff."""\nfrom periods import *\n\n'+s)
(p/'kernel.diff').write_text(''.join(difflib.unified_diff(orig.splitlines(True),s.splitlines(True),fromfile='PF19_segment_kernel',tofile='PF20_segment20')))
