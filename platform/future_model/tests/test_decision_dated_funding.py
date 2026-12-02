from datetime import UTC, datetime

import pytest

from psychohistory.decision_conversation import ConversationHub
from psychohistory.decision_conversation_api import invoke


RULE = "「九榆学费」的首期款要靠「蓝桥助学」这笔补助。没到账就付不起。"
DUE = "「九榆学费」的首期款的付款截止日期为2026年12月10日（含当天）。"
RECEIPT = "我在2026-12-10收到了「蓝桥助学」。"
OPERATION = "evaluate_funding_consequence"
NOW = datetime(2026, 12, 12, tzinfo=UTC)


def request(hub, op, view=None, **body):
    if view:
        body.update({key: view[key] for key in ("session_id", "session_instance", "revision")})
    return invoke(hub, op, body, release=True)


def selector(view):
    return {key: view["semantic"]["funding_timing"][key] for key in ("candidate_id", "source_revision")}


@pytest.mark.parametrize(("due", "received", "expected"), [
    (DUE, RECEIPT, "DOES_NOT_APPLY"),
    (DUE.replace("含当天", "不含当天"), RECEIPT, "APPLIES"),
    (DUE, RECEIPT.replace("12-10", "12-11"), "APPLIES"),
])
def test_actual_receipt_time_applies_the_rule_without_inventing_a_balance(due, received, expected):
    hub = ConversationHub(clock=lambda: NOW)
    view = request(hub, "start", question=RULE)
    view = request(hub, "turn", view, text=due)
    view = request(hub, "turn", view, text=received)
    pending = view["semantic"]["funding_timing"]
    assert pending["preliminary"]["status"] == expected and pending["authority"] == "NONE"
    assert view["analysis"] is None and not view["claims"] and view["resources"] is None
    with pytest.raises(PermissionError):
        request(hub, OPERATION, view, **selector(view))
    result = request(hub, OPERATION, view, confirmed=True, **selector(view))
    assert result["status"] == expected and result["basis"] == "USER_CONFIRMED_INPUTS"
    assert (result["payment"], result["funding"], result["authority"]) == ("「九榆学费」的首期款", "蓝桥助学", "NONE")
    assert {"balance", "amount", "solvency"}.isdisjoint(result)


@pytest.mark.parametrize(("due", "received"), [
    (DUE.replace("首期款", "房租"), RECEIPT),
    (DUE.replace("九榆学费", "木谷学费"), RECEIPT),
    (DUE.replace("「九榆学费」的", ""), RECEIPT),
    (DUE, RECEIPT.replace("蓝桥助学", "青山助学")),
    (DUE, RECEIPT.replace("我在", "我预计在")),
    (DUE.replace("（含当天）", ""), RECEIPT),
    (DUE, "同事说，" + RECEIPT),
])
def test_estimated_mismatched_or_unspecified_sources_do_not_project_a_funding_result(due, received):
    hub = ConversationHub(clock=lambda: NOW)
    view = request(hub, "start", question=RULE + due + received)
    assert not view["semantic"].get("funding_timing") and view["analysis"] is None
    assert not any(claim["field"] == "deadline" for claim in view["claims"])


def test_named_payment_can_use_a_different_pair_of_title_delimiters():
    hub = ConversationHub(clock=lambda: NOW)
    echo = DUE.replace("「九榆学费」", "《九榆学费》")
    view = request(hub, "start", question=RULE + echo + RECEIPT)
    picked = request(hub, OPERATION, view, confirmed=True, **selector(view))
    assert picked["status"] == "DOES_NOT_APPLY"
    assert picked["sources"]["deadline"]["payment_name"]["source"] == "九榆学费"


def test_a_payment_date_does_not_hide_an_independent_overall_deadline():
    hub = ConversationHub(clock=lambda: NOW)
    overall = "整体项目截止日期是2026年12月24日"
    view = request(hub, "start", question=overall + "。" + DUE)
    [deadline] = [item for item in view["claims"] if item["field"] == "deadline"]
    assert deadline["source"] == overall


@pytest.mark.parametrize("funding_last", [False, True])
def test_a_complete_unrelated_rule_in_a_previous_turn_cannot_restrict_the_next_domain(funding_last):
    eligibility = ("如果我错过「蓝桥助学」的截止日期，就会失去申请资格。"
                   "「蓝桥助学」的截止日期为2026年12月10日（含当天）。"
                   "我在2026-12-10提交了「蓝桥助学」。")
    funding = RULE + DUE + RECEIPT
    before, after = (eligibility, funding) if funding_last else (funding, eligibility)
    hub = ConversationHub(clock=lambda: NOW)
    initial = request(hub, "start", question=before)
    changed = request(hub, "turn", initial, text=after)
    key = "funding_timing" if funding_last else "deadline_eligibility"
    other_key = "deadline_eligibility" if funding_last else "funding_timing"
    assert changed["semantic"][key]["preliminary"]["status"] == "DOES_NOT_APPLY"
    assert other_key not in changed["semantic"]


def test_one_turn_can_recompute_two_complete_source_groups_without_combining_their_dates():
    eligibility = ("如果我错过「蓝桥助学」的截止日期，就会失去申请资格。"
                   "「蓝桥助学」的截止日期为2026年12月10日（含当天）。"
                   "我在2026-12-11提交了「蓝桥助学」。")
    hub = ConversationHub(clock=lambda: NOW)
    view = request(hub, "start", question=eligibility + RULE + DUE + RECEIPT)
    dates = view["semantic"]
    assert dates["funding_timing"]["preliminary"]["status"] == "DOES_NOT_APPLY"
    assert dates["deadline_eligibility"]["preliminary"]["status"] == "APPLIES"
    assert view["analysis"] is None
    with pytest.raises(ValueError):
        request(hub, OPERATION, view, confirmed=True, **{
            key: dates["deadline_eligibility"][key] for key in ("source_revision", "candidate_id")
        })


def test_funding_verification_can_cross_check_only_current_exact_actual_ledger_income():
    hub = ConversationHub(clock=lambda: NOW)
    start = request(hub, "start", question=RULE + DUE + RECEIPT)
    dates = {"as_of": "2026-12-12", "opening_date": "2026-12-01", "covered_through": "2026-12-12"}
    account = {"currency": "CNY", "opening_balance": "0", "opening_date": dates["opening_date"],
               "covered_through": dates["covered_through"]}
    events = [
        {"id": "real", "kind": "actual_income", "date": "2026-12-10", "amount": "100",
         "source": RECEIPT.removesuffix("。")},
        {"id": "estimate", "kind": "estimated_income", "date": "2026-12-10", "amount": "150",
         "source": RECEIPT.removesuffix("。")},
        {"id": "separate", "kind": "actual_income", "date": "2026-12-10", "amount": "200",
         "source": RECEIPT.replace("蓝桥助学", "青山助学").removesuffix("。")},
        {"id": "zero", "kind": "actual_income", "date": "2026-12-10", "amount": "0",
         "source": RECEIPT.removesuffix("。")},
    ]
    recorded = request(hub, "update_resources", start, confirmed=True,
                       resources={"as_of": dates["as_of"], "cash": {**account, "events": events}})
    selection = selector(recorded)
    for identifier, reason in (("estimate", "ACTUAL_RECEIPT_REQUIRED"), ("separate", "RECEIPT_SOURCE_MISMATCH"),
                               ("zero", "ACTUAL_RECEIPT_REQUIRED")):
        result = request(hub, OPERATION, recorded, confirmed=True, cash_event_id=identifier, **selection)
        assert (result["status"], result["reason"]) == ("UNKNOWN", reason)
    result = request(hub, OPERATION, recorded, confirmed=True, cash_event_id="real", **selection)
    assert result["status"] == "DOES_NOT_APPLY" and result["ledger_receipt"]["event_id"] == "real"
    assert result["ledger_receipt"]["currency"] == "CNY"
    assert "amount" not in result["ledger_receipt"]
    assert recorded["resources"]["state"]["cash"]["events"] == [{**event, "refund_of": None} for event in events]
    duplicated = request(hub, "update_resources", recorded, confirmed=True, resources={
        "as_of": dates["as_of"], "cash": {**account, "events": [*events, {**events[0], "id": "repeat"}]},
    })
    duplicate_result = request(hub, OPERATION, duplicated, confirmed=True, cash_event_id="real", **selector(duplicated))
    assert (duplicate_result["status"], duplicate_result["reason"]) == ("UNKNOWN", "AMBIGUOUS_RECEIPT_SOURCE")
    stale_base = request(hub, "start", question=RULE + DUE + RECEIPT)
    stale = request(hub, "update_resources", stale_base, confirmed=True,
                    resources={"as_of": "2026-12-11", "cash": {**account, "covered_through": "2026-12-11", "events": events}})
    result = request(hub, OPERATION, stale, confirmed=True, cash_event_id="real", **selector(stale))
    assert (result["status"], result["reason"]) == ("UNKNOWN", "CURRENT_CASH_LEDGER_REQUIRED")
