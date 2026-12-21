"""Descriptive synthetic feedback bridge using authenticated native record readback.
No actual user data; no learning/training, no native writes in projection.
Narrow explicit aggregate closure report, only exact same declared scope and units.
"""
import re
from datetime import datetime
from pf_contract import digest
from bridge import require,Closed

PATTERN=re.compile(r'虚构结项：(\d{4}-\d{2}-\d{2})至(\d{4}-\d{2}-\d{2})，含既有承诺总支出(\d+)(元|人民币)，总时间(\d+)(小时|分钟)，无剩余承诺，完成量未知。')
def project(records,epoch,decision_id):
    base={'authority':'NONE','training_allowed':False,'ledger_write':False,'causal_improvement':'UNKNOWN','completion':'UNKNOWN','unobserved_counterfactual':'UNKNOWN','status':'UNKNOWN'}
    record=records.get(epoch,decision_id) # authenticated local storage read; permission errors propagate
    try:
        action=record['action'];require(action,'no_recorded_action')
        snap=next(s for s in record['snapshots'] if s['revision']==action['revision'])
        require(snap['analysis_status']=='AVAILABLE' and snap['state']['confirmed'],'unavailable_frozen_snapshot')
        option=next(x for x in snap['state']['options'] if x['id']==action['option_id'])
        require(action['coverage'][option['id']]=='CHOSEN' and all(value=='UNOBSERVED' for key,value in action['coverage'].items() if key!=option['id']),'coverage')
        constraints={x['id']:x for x in snap['state']['constraints']};measures=option['measurements']
        require(set(constraints)=={'cash','time'} and set(measures)=={'cash','time'},'aggregate_scope')
        scope=constraints['cash']['horizon']
        require(scope==constraints['time']['horizon'] and scope is not None,'constraint_scope')
        def exact(k):
            m=measures[k];c=constraints[k]
            require(m['kind']=='synthetic' and m['unit']==c['unit'] and m['horizon']==scope and m['lower'] is not None and m['lower']==m['upper'],'unqualified_prediction')
            from decimal import Decimal
            n=Decimal(m['lower']);require(n==int(n) and 0<=n<=10**9,'numeric_bound');return int(n)
        predicted=[exact('cash'),exact('time')]
        reviews=record['reviews']; superseded={r['supersedes_review'] for r in reviews if 'supersedes_review' in r}
        active=[(i,r) for i,r in enumerate(reviews,1) if i not in superseded and r.get('withdrawn_at') is None]
        require(len(active)==1,'missing_or_multiple_active_observations')
        index,review=active[0]
        require(review['kind']=='synthetic' and review['option_id']==option['id'],'wrong_observation_kind_or_option')
        root=review;seen={index}
        while 'supersedes_review' in root:
            prev=root['supersedes_review'];require(type(prev) is int and 1<=prev<index and prev not in seen,'invalid_correction_lineage')
            seen.add(prev);root=reviews[prev-1]
            require(root['kind']=='synthetic' and root['option_id']==option['id'] and root['observed_at']==review['observed_at'],'correction_changes_observation_identity')
        require(datetime.fromisoformat(snap['confirmed_at'])<=datetime.fromisoformat(action['occurred_at'])<=datetime.fromisoformat(review['observed_at'])<=datetime.fromisoformat(review['recorded_at']),'chronology')
        m=PATTERN.fullmatch(review['observation']);require(m,'unqualified_actual_scope_or_completion')
        require(scope==m[1]+'/'+m[2],'period_mismatch')
        unit='yuan_local' if m[4]=='元' else 'CNY'
        require(unit==constraints['cash']['unit'] and constraints['time']['unit']=='min','unit_mismatch')
        observed=[int(m[3]),int(m[5])*(60 if m[6]=='小时' else 1)]
        require(all(0<=x<=10**9 for x in observed),'observation_value_bound')
        return {**base,'status':'DESCRIPTIVE_SYNTHETIC_ONLY','prediction_sha256':digest(snap['analysis']),'action_revision':action['revision'],
                'observation_index':index,'observation_sha256':digest(review),'option_id':option['id'],'scope':scope,
                'units':[unit,'min'],'predicted':predicted,'observed':observed,'difference':[b-a for a,b in zip(predicted,observed)],
                'observation_lineage':sorted(seen),'assumption':'explicit synthetic closure; no remaining commitments; task completion unknown'}
    except (Closed,ValueError,TypeError,KeyError,IndexError,StopIteration) as e:
        return {**base,'reason':str(e)}
