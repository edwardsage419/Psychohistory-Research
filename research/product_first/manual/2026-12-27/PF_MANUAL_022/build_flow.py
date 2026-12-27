"""Derive narrow PF20/PF21 consumer functions, never modify frozen sources."""
import ast,difflib
from pathlib import Path
p=Path(__file__).resolve().parent;prev=p.parent/'pf21';monthly=p.parent/'pf20'/'monthly.py'
def extract(path,name,kind=ast.FunctionDef):
    s=path.read_text();node=next(x for x in ast.parse(s).body if isinstance(x,kind) and x.name==name)
    return ast.get_source_segment(s,node)+'\n'
def change(s,a,b):
    assert s.count(a)==1,(a,s.count(a));return s.replace(a,b,1)
run20=extract(monthly,'run20');shift20=extract(monthly,'shift20')
run21=extract(prev/'kernel21.py','run21');shift21=extract(prev/'kernel21.py','shift21')
r=change(run20,'def run20(','def run22(')
r=change(r,'external_apply(st,b,a,z,cash,settled,external)','external_apply22(st,b,a,z,cash,settled,external,now.replace(second=0,microsecond=0))')
r=change(r,'status=remaining20(f)','status=remaining20(f);status["cash_flows22"]=flow_view22(port(f));status["overdue_obligations"]=overdue_status22(port(f))')
t=change(shift20,'def shift20(','def shift22(')
t=change(t,'run20(s,req[\'closing\']','run22(s,req[\'closing\']')
# In original shift flow the window log is appended after state summary; verify flow after append.
t=change(t,'    check20(fp)\n    return norm(f)','    check20(fp);status["cash_flows22"]=flow_view22(fp);status["overdue_obligations"]=overdue_status22(fp)\n    return norm(f)')
g=change(run21,'def run21(','def run22_gap(')
g=change(g,'external_apply21(st,b,a,z,cash,settled,external,recorded_at)','external_apply22(st,b,a,z,cash,settled,external,recorded_at)')
h=change(shift21,'def shift21(','def shift22_gap(')
h=change(h,'run21(s,req[\'closing\']','run22_gap(s,req[\'closing\']')
h=change(h,'    check20(fp)\n    return norm(f)','    check20(fp);status["cash_flows22"]=flow_view22(fp);status["overdue_obligations"]=overdue_status22(fp)\n    return norm(f)')
head='from kernel21 import *\nfrom flows import *\n\n'
(p/'kernel22.py').write_text(head+r+'\n'+t+'\n'+g+'\n'+h)
s=(prev/'recovery.py').read_text()
s=change(s,'from kernel21 import *\nfrom overdue import overdue_status,OVERDUE_KIND,OVERDUE_SCOPE','from kernel22 import *\nfrom flows import overdue_status22 as overdue_status')
s=change(s,'f,r=shift21(f,q,cut,snaps,month_close=close,recorded_at=now)','f,r=shift22_gap(f,q,cut,snaps,month_close=close,recorded_at=now)')
s=change(s,'closing_balances=r[\'closing_actual\'][\'closing_accounts\'],lifetime=r[\'closing_actual\'][\'lifetime\'],','closing_balances=r[\'closing_actual\'][\'closing_accounts\'],lifetime=r[\'closing_actual\'][\'lifetime\'],cash_flows22=r[\'resources\'][\'cash_flows22\'],')
s=change(s,'status[\'overdue_obligations\']=overdue_status(fp);return','status[\'overdue_obligations\']=overdue_status(fp);status[\'cash_flows22\']=flow_view22(fp);return')
s=change(s,'overdue_obligations=overdue_status(p),active_tasks','overdue_obligations=overdue_status(p),cash_flows22=flow_view22(p),active_tasks')
s=change(s,'class RecoveryHistory(MonthlyHistory):','class FlowHistory(MonthlyHistory):')
anchor="    def recovery_draft(self,owner,token):"
method='''    def flow_draft(self,owner,token):
        try:
            with self.lock,self.j.tx() as db:
                s,g,h=self.j.read(db,owner,token);p=port(s);check_recovery(p)
                return safe('DRAFT_ONLY',record_write=False,generation=g,basis_hash=hashval(p['basis']),**flow_actions22(p,self.hub._clock()))
        except (ValueError,TypeError,KeyError,AttributeError,IndexError,OverflowError,sqlite3.Error) as e:return safe('UNKNOWN',reason=str(e),record_write=False)
'''
s=change(s,anchor,method+anchor)

s=change(s,"                out['progress']['resources']['overdue_obligations']=overdue_status(p)","                out['progress']['resources']['overdue_obligations']=overdue_status(p)\n                out['progress']['resources']['cash_flows22']=flow_view22(p)")
# Replace those three current-month body methods with the PF20 versions consuming the new normal kernel.
mp=monthly.read_text();cl=next(x for x in ast.parse(mp).body if isinstance(x,ast.ClassDef) and x.name=='MonthlyHistory')
for name,oldcall,newcall in [('month_body','shift20(','shift22('),('advance_body','run20(','run22('),('report_body','run20(','run22(')]:
    orig=next(n for n in cl.body if isinstance(n,ast.FunctionDef) and n.name==name)
    origtext='    '+ast.get_source_segment(mp,orig)+'\n'
    origtext=origtext.replace(oldcall,newcall)
    lines=origtext.splitlines(True)
    lines.insert(1,'        self.verify_recovery_if_month(s)\n')
    origtext=''.join(lines)
    root=ast.parse(s);cs=next(x for x in root.body if isinstance(x,ast.ClassDef) and x.name=='FlowHistory')
    old=next(n for n in cs.body if isinstance(n,ast.FunctionDef) and n.name==name)
    oldtext='    '+ast.get_source_segment(s,old)+'\n'
    s=change(s,oldtext,origtext)
# Avoid conflict with inherited name from imported PF21; the generated class retains all receipt and authorization methods.
(p/'gateway22.py').write_text(s)
base=head+run20+'\n'+shift20+'\n'+run21+'\n'+shift21
(p/'kernel.diff').write_text(''.join(difflib.unified_diff(base.splitlines(True),(p/'kernel22.py').read_text().splitlines(True),fromfile='PF20/PF21 frozen functions',tofile='PF22')))
(p/'gateway.diff').write_text(''.join(difflib.unified_diff((prev/'recovery.py').read_text().splitlines(True),s.splitlines(True),fromfile='PF21 recovery',tofile='PF22 gateway')))
