"""Run with PYTHONPATH pointing at hash-verified CG11 source modules.
Uses actual lexical candidate, proposal graph and trial compiler functions.
Does not run the conversation host, legacy query path, save or API.
"""
import json
from hashlib import sha256
from pathlib import Path
from psychohistory.decision_language import _lexical_candidates
from psychohistory.evidence_graph import proposals
from psychohistory.trial_compiler import compile_trial


def run(texts):
    turns=[]
    for text in texts:
        dg=sha256(text.encode()).hexdigest()
        turns.append({'raw_turn':{'raw_sha256':dg}, 'candidates':_lexical_candidates(text,dg,compose=True,qualify_unit_tails=True,extended_dimensions=True)})
    graph=proposals(texts,turns)
    projection=compile_trial(texts,'probe',len(texts),sha256(json.dumps(texts,ensure_ascii=False).encode()).hexdigest(),graph)
    return {'answer':projection['answer'], 'reason':projection['reason'], 'fields':projection['fields'], 'links':projection['links'], 'authority':projection['authority'], 'parameters':projection['complete']['parameters'], 'quantity_candidates':sum(len(t['candidates']) for t in turns), 'proposal_nodes':len(graph['nodes'])}


def main():
    cases=json.loads(Path(__file__).with_name('public_cases.json').read_text())['cases']
    cases=[(c['id'],[c['text']]) for c in cases]+[(c['id']+'-followup',[c['text'],c['followup']['text']]) for c in cases]+[
       ('control_budget',['预算100人民币，书费40人民币，车费50人民币，够吗']),
       ('control_time',['可用一小时，阅读用四十到七十分钟，够吗','阅读改为八十分钟']),
       ('control_refund',['已付90人民币，退款30人民币，净支出多少']),
       ('control_missing_currency',['预算80，书费40，够吗']),
       ('control_conditional',['如果报销，预算80人民币，书费40人民币，够吗']),
       ('cross_resource',['预算100人民币，可用60分钟，书费40人民币，阅读用30分钟，够吗'])]
    out=[{'id':name,'texts':texts,**run(texts)} for name,texts in cases]
    print(json.dumps(out,ensure_ascii=False,indent=2))

if __name__=='__main__': main()
