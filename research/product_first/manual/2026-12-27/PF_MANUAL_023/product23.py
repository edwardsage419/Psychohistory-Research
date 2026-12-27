"""Product research facade: one read-only entry, same-snapshot native comparison, consented feedback."""
from gateway22 import FlowHistory, safe, port, hashval, need, norm, clock
from intent23 import evaluate
from presentation23 import present
from datetime import timedelta
from copy import deepcopy
import sqlite3

SAVE_RETRO='确认仅在本机保存这条历史复盘及数量证据'
ERR=(ValueError,TypeError,KeyError,AttributeError,IndexError,OverflowError,sqlite3.Error)

class ProductHistory(FlowHistory):
    def ask(self,owner,token,turns):
        try:
            with self.lock,self.j.tx() as db:
                self.j.read(db,owner,token)
                a=evaluate(turns);return dict(a,presentation=present(a))
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)

    def compare_saved(self,owner,token,options):
        """Read all alternative groups under one generation; no resource reserve or selection."""
        try:
            with self.lock,self.hub._lock,self.j.tx() as db:
                s,g,h=self.j.read(db,owner,token)
                need(isinstance(options,list) and 1<=len(options)<=12,'bounded_comparison')
                names=[x['id'] for x in options]
                need(all(isinstance(x,str) and 0<len(x)<=80 for x in names) and len(set(names))==len(names),'unique_option_ids')
                p=port(s);basis=p['basis'];rows=[]
                for i,option in enumerate(options):
                    try:
                        sel=option['selection'];bid='pf23-review:'+hashval([g,i,sel])[:32]
                        b=self.portfolio_body(s,g,owner,bid,sel);v=b['result']
                        rows.append(dict(id=option['id'],status=v['status'],caps=v.get('caps'),placements=v.get('placements'),reason=v.get('reason'),source_hashes=b['source_hashes']))
                    except ERR as e:
                        rows.append(dict(id=option['id'],status='UNKNOWN',reason=str(e)))
                return safe('COMPARISON_ONLY',generation=g,basis_hash=hashval(basis),basis_as_of=basis['as_of'],rows=rows,selected=None,record_write=False)
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)

    def retro_body(self,s,g,owner,record,turns):
        need(isinstance(record,str) and 1<=len(record)<=80 and record.strip()==record,'record_identity_required')
        need(record not in s.get('retro23',{}),'record_exists')
        a=evaluate(turns)
        need(a['status']=='REVIEW_READY' and a['save_preview_allowed'],'specific_period_and_authorization_required')
        state=a['state'];f=state['feedback'];now=self.hub._clock();period=state['period']
        # Only explicitly historical weeks/months; relative period is anchored to review date.
        d=now.date()
        if period=='上周':
            end=d-timedelta(days=d.weekday());start=end-timedelta(days=7)
        elif period=='上月':
            end=d.replace(day=1);start=(end-timedelta(days=1)).replace(day=1)
        else:raise ValueError('historical_period_required')
        val=dict(subject=f['subject'],period=period,start=str(start),end_exclusive=str(end),timezone_offset=str(now.utcoffset()),reported_at=now.isoformat(),planned_minutes=a['planned_minutes'],observed_minutes=a['observed_minutes'],delta_minutes=a['delta_minutes'],learning_outcome=None,causal_improvement=None,counterfactual=None,prospectively_frozen=False,quantity_evidence=[f['planned'],f['observed']],authorization_evidence=state['authorization_evidence'],source_hash=hashval(turns),qualification='RETROSPECTIVE_USER_REPORT_NOT_PROSPECTIVE_FORECAST')
        # No raw turns written; opaque hash and exact selected quantity span evidence only.
        return norm(dict(owner=owner,generation=g,record=record,action=SAVE_RETRO,reviewed_at=now.isoformat(),value=val))

    def retro_review(self,owner,token,record,turns):
        try:
            with self.lock,self.hub._lock,self.j.tx() as db:
                s,g,h=self.j.read(db,owner,token);b=self.retro_body(s,g,owner,record,turns)
                # Ephemeral source turns only for revalidation. Stored row excludes turns.
                body=dict(b,ephemeral_turns=deepcopy(turns))
                return self.issue('retro23',body,dict(action=SAVE_RETRO,record=record,fields=b['value'],warning='仅保存本人报告的计划与实际投入；无法评价学习效果；不写资源账本、不授权训练。'))
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)

    def retro_accept(self,owner,token,nonce,digest,action):
        try:
            with self.lock,self.hub._lock,self.j.tx(True) as db:
                b=self.take('retro23',nonce,digest,owner,action);s,g,h=self.j.read(db,owner,token)
                fresh=self.retro_body(s,g,owner,b['record'],b['ephemeral_turns'])
                # Allow time to pass within the same anchored reporting day; record actual accept time separately.
                prev={k:v for k,v in b.items() if k!='ephemeral_turns'}
                v=fresh['value'];w=prev['value'];v['reported_at']=w['reported_at'];fresh['reviewed_at']=prev['reviewed_at']
                need(fresh==prev,'record_generation_or_period_changed')
                payload=dict(b['value'],accepted_at=self.hub._clock().isoformat())
                s.setdefault('retro23',{})[b['record']]=dict(value=payload,digest=hashval(payload))
                n=self.j.write(db,owner,s,g,h,dict(kind='retrospective23',record=b['record'],record_hash=hashval(payload)))
            self.items.pop(nonce,None)
            return safe('SAVED_RETROSPECTIVE_ONLY',generation=n,record_write=True,record=b['record'],result=payload)
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)

    def retrospective_records(self,owner,token):
        try:
            with self.lock,self.j.tx() as db:
                s,g,h=self.j.read(db,owner,token);records=s.get('retro23',{})
                need(all(hashval(x['value'])==x['digest'] for x in records.values()),'record_integrity')
                return safe('RECORDS_ONLY',generation=g,records=records,record_write=False)
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)
