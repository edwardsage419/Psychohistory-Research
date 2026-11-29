"""Stress the frozen coordinated-target rule away from its original fixtures."""
import json

from diagnose_cr02_coordinated_targets import CLASSES, bounded
from psychohistory.decision_conversation import ConversationHub

GUARDS = "如果风雪加重，如果班车停运，"
CASES = (
    ("same_subject", "我就改乘地铁", "并且", "我取消车票", True),
    ("negative_left", "我就不订车", "或者", "我改乘地铁", True),
    ("negative_right", "我就取消车票", "并且", "我不再订车", True),
    ("second_subject", "我就改乘地铁", "或者", "家人来接我", True),
    ("first_subject", "家人就来接我", "或者", "我改乘地铁", True),
    ("two_subjects", "站方就安排接驳", "并且", "家人取消预约", True),
    ("omitted_subject", "我就取消车票", "并且", "改签地铁联票", True),
    ("lexical_speech", "我就说明取消原因", "并且", "我提交退款申请", True),
    ("uncertain_modal", "我就取消车票", "或者", "我也许会改签", False),
    ("probably_modal", "我就取消车票", "或者", "我大概会改签", False),
    ("nonassertive_example", "我就取消车票", "并且", "我改乘地铁仅为示例", False),
    ("quoted_branch", "我就取消车票", "并且", "我记录『改乘地铁』这一建议", False),
    ("reported_branch", "我就取消车票", "或者", "我听说车站会关门", False),
    ("uncertain_quantity", "我就取消车票", "或者", "我大概每周最多到岗两天", False),
)


def run():
    hub = ConversationHub()
    rows = {}
    for name, left, link, right, exact_expected in CASES:
        text = f"{GUARDS}{left}，{link}{right}。"
        left_start = len(GUARDS)
        link_start = left_start + len(left) + 1
        right_start = link_start + len(link)
        expected = [CLASSES[link], [left_start, link_start - 1], [link_start, right_start],
                    [right_start, right_start + len(right)]] if exact_expected else None
        candidate = bounded(text)
        if candidate:
            assert [text[start:end] for start, end in candidate[1:]] == [left, link, right]
        view = hub.start(text, release=True)
        assert view["analysis"] is None
        claims = view["claims"]
        assert all(claim["status"] != "USER_CONFIRMED" for claim in claims)
        if not exact_expected:
            confirmed = hub.confirm(view["session_id"], view["revision"], accept_context=True,
                                    session_instance=view["session_instance"])
            assert confirmed["analysis"] is None
            assert all(claim["status"] != "USER_CONFIRMED" for claim in confirmed["claims"])
        rows[name] = {"text": text, "expected": expected, "candidate": candidate,
                      "claim_kinds": [claim["kind"] for claim in claims]}
    positive = [row for row in rows.values() if row["expected"]]
    abstain = [row for row in rows.values() if row["expected"] is None]
    return {"cases": rows, "exact": sum(row["candidate"] == row["expected"] for row in positive),
            "positives": len(positive), "false_proposals": sum(row["candidate"] is not None for row in abstain),
            "abstention_cases": len(abstain)}


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False, indent=2))
