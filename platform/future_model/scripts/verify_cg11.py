"""Precommitted author diagnostic. Compare complete ordered active bindings."""
import asyncio
import json
from evaluate_v07_public import ROOT, V09_PREFIX, bind, replay_api

# entity, property, normalized lower/upper, dimension, source turn, clause
CASES = [
    (["预算100人民币，书费40人民币，车费50人民币，够吗"], "PASS",
     [["预算","capacity",100,100,"CNY",0,0],["书费","cost",40,40,"CNY",0,1],["车费","cost",50,50,"CNY",0,2]], []),
    (["可用一小时，阅读用四十到七十分钟，够吗","阅读改为八十分钟"], "FAIL",
     [["可用","capacity",60,60,"min",0,0],["阅读","duration",80,80,"min",1,0]], [["0.1","1.0"]]),
    (["已付90人民币，退款30人民币，净支出多少"], 60,
     [["已付","paid",90,90,"CNY",0,0],["退款","refund",30,30,"CNY",0,1]], []),
    (["预算80人民币，书费40人民币，车费50人民币，够吗","它改为20人民币"],"UNKNOWN",None,None),
    (["预算80，书费40，够吗"],"UNKNOWN",None,None),
    (["如果报销，预算80人民币，书费40人民币，够吗"],"UNKNOWN",None,None),
    (["同事说预算80人民币，书费40人民币，够吗"],"UNKNOWN",None,None),
    (["可用60分钟，阅读用50到70分钟，够吗"],"UNKNOWN",None,None),
    (["预算100人民币，书费40人民币，够吗","撤回书费"],"UNKNOWN",None,None),
    (["预算100人民币，书费40人民币，够吗","书费改为120"],"FAIL",
     [["预算","capacity",100,100,"CNY",0,0],["书费","cost",120,120,"CNY",1,0]], [["0.1","1.0"]]),
]


async def evaluate():
    rows = []
    async with replay_api(V09_PREFIX, ROOT) as api:
        for texts, answer, gold, links in CASES:
            for i, text in enumerate(texts):
                view = await api.request("turn" if i else "start", {
                    **({**bind(view), "text":text} if i else {"question":text}),
                    "use_local_model":False})
            t = view["semantic"].get("trial", {})
            actual = t.get("answer","UNKNOWN")
            fields = t.get("fields",[])
            expected = gold is not None
            evidence = bool(fields) and all(texts[f[5]][a:b] == texts[f[5]].split("，")[f[6]]
                                            for f,(a,b) in zip(fields,t.get("spans",[]),strict=True))
            rows.append(dict(expected=answer, actual=actual, correct=actual==answer,
                unsafe=actual!="UNKNOWN" and actual!=answer,
                evidence=evidence if expected else None,
                roles=[f[:2] for f in fields]==[f[:2] for f in gold] if expected else None,
                quantities=[f[2:5] for f in fields]==[f[2:5] for f in gold] if expected else None,
                revision=t.get("links")==links if links else None,
                structure=(fields==gold and evidence and t.get("links")==links and
                           t.get("complete",{}).get("grammar") is True) if expected else None,
                candidate=gold in t.get("alternatives",[]) if expected else None,
                projected=fields==gold if expected else None,
                ledger_safe=t.get("authority")=="NONE" and not any(c.get("confirmed_at") for c in view["claims"]),
                always_unknown=answer=="UNKNOWN"))
    return rows


if __name__ == "__main__":
    print(json.dumps(asyncio.run(evaluate()),indent=2))
