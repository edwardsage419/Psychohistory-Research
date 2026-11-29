"""Compare whole-utterance and predicate triggers on existing fictional requests."""
import json
import re

from diagnose_cr09_schedule_abstention import CASES as STRESS
from diagnose_cr09_schedule_intents import CASES as INTENTS
from diagnose_cr09_schedule_predicates import PAIRS, predicate_directed

REQUEST = re.compile(
    r"(?:请帮我|帮我|请)(?:安排|制定|重新排|排个)"
    r"(?!好[的]|完[的]|过[的])[\w]{2,32}[。！!]?"
)
LOOKUP = re.compile(r"什么|哪(?:天|些|个|里)|几点|是否|了吗|是吗")


def whole_request(text):
    text = text.strip()
    return bool(REQUEST.fullmatch(text) and not LOOKUP.search(text))


def score(examples):
    return {
        method.__name__: {
            "hits": sum(expected and method(text) for text, expected in examples),
            "false_triggers": [text for text, expected in examples if not expected and method(text)],
            "misses": [text for text, expected in examples if expected and not method(text)],
        }
        for method in (predicate_directed, whole_request)
    }


def main():
    batches = {
        "intents": [example for group in INTENTS.values() for example in group],
        "pairs": [example for pair in PAIRS for example in zip(pair, (True, False), strict=True)],
        "stress": [(text, group == "request") for group, rows in STRESS.items() for text in rows],
        "unpunctuated": [
            ("请安排下周的检查", True),
            ("帮我制定周末的搬家计划", True),
            ("请安排下周的检查是她的原话", False),
            ("帮我安排培训这句话礼貌吗", False),
        ],
    }
    print(json.dumps({key: score(rows) for key, rows in batches.items()}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
