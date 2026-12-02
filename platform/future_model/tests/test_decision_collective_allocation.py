from pathlib import Path

import pytest

from psychohistory.decision_conversation import ConversationHub
from psychohistory.decision_conversation_api import invoke
from psychohistory.decision_language import interpret


FIXTURE = Path(__file__).resolve().parents[1] / "data/cg02_collective_allocation.tsv"
CASES = [line.split("\t") for line in FIXTURE.read_text().splitlines() if line and not line.startswith("#")]


@pytest.mark.parametrize(("family", "count", "total", "limit", "unit", "outcome", "raw"), CASES,
                         ids=[f"{index}-{case[0]}" for index, case in enumerate(CASES)])
def test_collective_resource_allocation_composes_current_source_roles(family, count, total, limit, unit, outcome, raw):
    semantic = interpret(raw, compose=True)["semantic"]
    allocations = semantic.get("collective_allocations", [])
    if count == "-":
        assert not allocations
        return
    [reading] = allocations
    assert (reading["count"], reading["total"], reading["limit"], reading["unit"], reading["result"]) == (
        int(count), total, limit, unit, outcome,
    )
    assert reading["authority"] == "NONE" and not semantic["claim_candidates"]
    for anchor in reading["sources"].values():
        span = anchor["span"]
        assert raw[span["start"]:span["end"]] == anchor["source"]


@pytest.mark.parametrize("raw", [
    "两家老人不需要照顾。本月我只有十天假。先各留五天。",
    "两家老人未必要照顾。本月我只有十天假。先各留五天。",
    "两家老人和三家孩子要照顾。本月我只有十天假。先各留五天。",
    "两家老人或三家孩子要照顾。本月我只有十天假。先各留五天。",
    "两家老人要照顾。本月我只有十天假。先各留五天。每家还需要两天。",
    "两户老人中只有一人需要照顾。本月我只有十天假。先各留五天。",
    "两家老人只有一半需要照顾。本月我只有十天假。先各留五天。",
    "两家老人不是都需要照顾。本月我只有十天假。先各留五天。",
    "两家老人不一定需要照顾。本月我只有十天假。先各留五天。",
    "两家老人二选一需要照顾。本月我只有十天假。先各留五天。",
    "两家老人任选其一需要照顾。本月我只有十天假。先各留五天。",
    "两家老人据说都要照顾。本月我只有十天假。先各留五天。",
    "两家老人同事说需要照顾。本月我只有十天假。先各留五天。",
    "两家老人假设都需要照顾。本月我只有十天假。先各留五天。",
    "两家老人无需照顾。本月我只有十天假。先各留五天。",
    "两家老人是否要照顾。本月我只有十天假。先各留五天。",
    "两家老人去年需要照顾。本月我只有十天假。先各留五天。",
    "两组工人之一需要准备材料。本周我只有两公斤木料。先各留一公斤。",
    "两家老人之一需要照顾。本月我只有十天假。先各留五天。",
    "两家老人中的一人需要照顾。本月我只有十天假。先各留五天。",
    "两户住户中的那位老人需要照顾。本月我只有十天假。先各留五天。",
    "两家老人视身体情况需要照顾。本月我只有十天假。先各留五天。",
    "两家老人除非无人负责才需要照顾。本月我只有十天假。先各留五天。",
    "两家老人要照顾？本月我只有十天假。先各留五天。",
    "我需要照顾两家老人吗？本月我只有十天假。先各留五天。",
    "两家老人要照顾。这天我只有十天假。先各留五天。",
    "两家老人要照顾。本月我只有十天假。先各留五天，到时候看谁更需要，再挪钱可行吗？",
    "两家老人要照顾。本月我只有十天假。先各留五天，到时候看谁更需要，再挪到下月可行吗？",
    "两家老人要照顾。本月我只有十天假。先各留五天，到时候看谁更需要，再挪额外两天可行吗？",
])
def test_group_negation_competing_counts_and_additional_demands_abstain(raw):
    assert not interpret(raw, compose=True)["semantic"].get("collective_allocations")


def test_later_transfer_is_retained_as_unconfirmed_while_initial_reservation_is_exact():
    raw = "两队工人要准备材料，本周我只有两公斤木料。先各留一公斤，之后看哪队更需要，再挪两百克可行吗？"
    [result] = interpret(raw, compose=True)["semantic"]["collective_allocations"]
    assert result["total"] == result["limit"] == "2000"
    assert result["followup"]["source"] == "再挪两百克可行吗" and result["authority"] == "NONE"


def test_native_preview_shows_preliminary_reservation_without_a_plan_or_confirmation():
    raw = "两处展厅要布置。本周我只有两公斤木料。先各留五百克。"
    hub = ConversationHub()
    view = invoke(hub, "start", {"question": raw}, release=True)
    assert view["analysis"] is None and not view["claims"] and not view["state"]["constraints"]
    assert "2 × 500 克 = 1000 克" in view["summary"]["conclusion"]
    assert "2000 克" in view["summary"]["conclusion"]
    assert view["summary"]["focus"] is None


@pytest.mark.parametrize("separate", [False, True])
def test_collective_preview_resumes_the_older_gate_only_with_explicit_separation(separate):
    def request(operation, view=None, **body):
        if view:
            body.update({key: view[key] for key in ("session_id", "session_instance", "revision")})
        return invoke(hub, operation, body, release=True)

    hub = ConversationHub()
    view = request("start", question=("我想在「方案甲」和「方案乙」之间选一个。"
                                      "方案甲费用200元。方案乙费用300元。预算不能超过250元。"))
    initial = request("confirm", view, accept_context=True, claim_ids=[item["id"] for item in view["claims"]],
                      option_ids=[item["id"] for item in view["options"]])
    text = ("另外算一下。" if separate else "") + "两家老人要照顾。本月我只有十天假。先各留五天。"
    draft = request("turn", initial, text=text)
    assert draft["analysis"] is None and draft["semantic"]["turns"][-1]["collective_allocations"]
    assert "2 × 5 天 = 10 天" in draft["summary"]["conclusion"]
    view = request("confirm", draft, accept_context=True)
    assert view["state"]["constraints"] == initial["state"]["constraints"]
    if separate:
        assert [row["status"] for row in view["analysis"]["feasibility"]] == ["ACCEPT", "REJECT"]
    else:
        assert view["analysis"] is None
