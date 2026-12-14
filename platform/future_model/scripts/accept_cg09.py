"""For an independent custodian. JSON arrays of fictional turns in, claims out.

No expected labels or personal records accepted. The custodian runs their own
scorer and controls storage of stdout. Do not commit inputs or stdout.
"""
import json
import sys
from psychohistory.decision_query import RawTurn, replay, MAX_BYTES, MAX_QUERY_TURNS


def predict(turns):
    if (not isinstance(turns,list) or not 1 <= len(turns) <= MAX_QUERY_TURNS
            or any(not isinstance(s,str) or not s.strip() for s in turns)
            or sum(len(s.encode()) for s in turns)>MAX_BYTES):
        raise ValueError("invalid episode")
    raw = [RawTurn(t,"0"*32,i+1,i,0) for i,t in enumerate(turns)]
    result = replay(raw,revision=len(raw))
    if result.get("authority") != "NONE":
        raise RuntimeError("unexpected authority")
    return result


if __name__ == "__main__":
    for line in sys.stdin:
        print(json.dumps(predict(json.loads(line)),ensure_ascii=False))
