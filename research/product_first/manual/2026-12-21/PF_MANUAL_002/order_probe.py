"""Permute independently explicit clause blocks; execute actual v9 invoke/host.
The development contract was fixed before role-slot reordering was implemented.
"""
import json,itertools,tempfile
from pathlib import Path
from datetime import datetime,UTC
from psychohistory.decision_conversation import ConversationHub
from psychohistory.decision_conversation_api import invoke
from psychohistory.decision_parser_registry import compositional_registry
from bridge import project

AS_OF='2026-12-21'

def main():
    contract=json.loads(Path(__file__).with_name('order_contract.json').read_text()); output={}
    with tempfile.TemporaryDirectory():
        h=ConversationHub(release_candidate_parsers=compositional_registry(),clock=lambda:datetime(2026,12,21,12,tzinfo=UTC))
        for kind in ('cash','time'):
            d=contract[kind];rows=[]
            for order in itertools.permutations(range(len(d['blocks']))):
                text='，'.join(d['blocks'][i] for i in order)+'。'; v=invoke(h,'start',{'question':text,'use_local_model':False},release=True); b=project(v,AS_OF)
                rows.append({'order':order,'status':b['status'],'value':b['value'],'reason':b.get('reason'),'correct': b['status']==d['expected_status'] and b['value']==d['expected_value'], 'native_trial':v['semantic'].get('trial',{}).get('answer'),'proof':[{'id':p['id'],'role':p['role'],'turn':p['turn'],'quantity_span':p['quantity_span']} for p in b['proof']]})
            output[kind]={'n':len(rows),'correct':sum(x['correct'] for x in rows),'rows':rows}
        negatives=[]
        for n in contract['negatives']:
            v=invoke(h,'start',{'question':n['text']},release=True);b=project(v,AS_OF);negatives.append({**n,'actual':b['status'],'detail':b.get('reason'),'correct':b['status']=='OUTSIDE_FRAGMENT'})
        output['negative']={'n':len(negatives),'correct':sum(x['correct'] for x in negatives),'rows':negatives}
    print(json.dumps(output,indent=2,ensure_ascii=False))

if __name__=='__main__': main()
