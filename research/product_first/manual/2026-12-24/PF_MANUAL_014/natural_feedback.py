"""Existing PF9 source/role chart reused for bounded actual-only feedback.
Explicit record selection + synthetic server-owned native session mapping remain required.
"""
from decision_history import *
from role_chart import native_sources,chart,clauses,parse,require
class NaturalHistory(History):
    def parse_report(self,owner,binding,tasks):
        require(self.owns_session(owner,binding) is True,'source_session_owner_not_verified')
        from itertools import product
        v=self.options._live(binding);sources=native_sources(v);lattices=[chart(raw) for raw,r in sources]
        count=1
        for paths in lattices:count*=len(paths)
        require(count<=128,'joint_chart_limit')
        candidates=[]
        for paths in product(*lattices):
            try:
                seen={};receipts=[];unknown=False
                for path,(_,r) in zip(paths,sources,strict=True):
                    prev=None # No implicit cross-turn referent.
                    for clause in clauses(path):
                        a=parse(clause)
                        if a[0]=='outcome_unknown':
                            require(not unknown,'duplicate_outcome_unknown');unknown=True;prev=None;continue
                        require(a[0]=='actual','actual_only_report')
                        n=a[1] or prev;q=a[2]
                        require(n in tasks and (n,q.dim) not in seen,'unknown_or_duplicate_task_role')
                        seen[n,q.dim]=q.value;prev=n
                        receipts.append(dict(task=n,dimension=q.dim,amount=q.value,revision=r['revision'],span=q.receipt(r['revision'])['span'],surface=q.text))
                require(bool(seen),'no_observed_field')
                values={k:sum(seen[n,d] for n in tasks) if all((n,d) in seen for n in tasks) else None for k,d in [('minor',0),('minutes',1)]}
                missing={k:[n for n in tasks if (n,d) not in seen] for k,d in [('minor',0),('minutes',1)]}
                values.update(score=None,score_metric=None)
                question=None
                if values['minor'] is None and values['minutes'] is None:
                    m=min(len(x) for x in missing.values())
                    qs=['、'.join(x)+('实际花费' if k=='minor' else '实际用时') for k,x in missing.items() if len(x)==m]
                    question='先补充'+'，或'.join(qs)+'，即可核对一项完整总量。'
                candidates.append(norm(dict(values=values,receipts=receipts,source_sha256=[r['raw_sha256'] for _,r in sources],unparsed_score=True,question=question,missing=missing)))
            except ValueError:continue
        require(len(candidates)==1,'no_unique_actual_role')
        return candidates[0]
    def natural_body(self,s,g,owner,record,rev,obs,at,binding):
        row=s['records'].get(record);require(row and len(row['versions'])==rev,'record_revision_required')
        f=row['versions'][-1]['forecast'];p=self.parse_report(owner,binding,f['tasks'])
        if p['question']:return dict(partial=p)
        b=self.observation_body(s,g,owner,record,rev,0,'add',obs,p['values'],at,'native:'+hashval(p['source_sha256']))
        return norm(dict(owner=owner,action=REPORT,binding=binding,report=b,source=p))
    def natural_review(self,owner,token,record,rev,obs,at,binding):
        try:
            with self.lock,self.hub._lock,self.j.tx() as db:
                s,g,_=self.j.read(db,owner,token);b=self.natural_body(s,g,owner,record,rev,obs,at,binding)
                if 'partial' in b:return safe('NEEDS_CLARIFICATION',preview=b['partial'],question=b['partial']['question'],record_write=False)
                f=s['records'][record]['versions'][-1]['forecast']
                return self.issue('natural',b,dict(action=REPORT,record=record,revision=rev,report=b['report']['observation'],
                   source=b['source'],comparison=feedback(f,b['report']['observation']),qualification='任务标签由所选记录限定；仅本人报告，未核实；未完整报告的总量和收益保持未知'))
        except (ValueError,KeyError,TypeError,PermissionError,IndexError,OverflowError) as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def natural_accept(self,owner,token,nonce,digest,action):
        try:
            with self.lock,self.hub._lock,self.j.tx(True) as db:
                b=self.take('natural',nonce,digest,owner,action);s,g,h=self.j.read(db,owner,token);r=b['report'];o=r['observation']
                fresh=self.natural_body(s,g,owner,r['record'],r['revision'],o['id'],o['at'],b['binding'])
                need(fresh==b,'source_or_journal_changed')
                v=s['records'][r['record']]['versions'][-1];v['observations'].append(o)
                n=self.j.write(db,owner,s,g,h,{'kind':'feedback','record':r['record'],'forecast_revision':r['revision'],'report_revision':1,'report_hash':hashval(o)})
            self.items.pop(nonce,None)
            return safe('SAVED_REPORTED_FEEDBACK_ONLY',record_write=True,generation=n,comparison=feedback(v['forecast'],o))
        except (ValueError,KeyError,TypeError,PermissionError,IndexError,OverflowError,sqlite3.Error) as e:return safe('UNKNOWN',reason=str(e),record_write=False)
