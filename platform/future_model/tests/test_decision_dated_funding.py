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


SECOND_RULE = "「芷川器材」的押金要靠「松林资助」这笔补助。没到账就付不起。"
SECOND_DUE = "《芷川器材》的押金的付款截止日期为2026-12-10（不含当天）。"
SECOND_RECEIPT = "我在2026-12-10收到了「松林资助」。"


@pytest.mark.parametrize("clauses", [
    (RULE, DUE, RECEIPT, SECOND_RULE, SECOND_DUE, SECOND_RECEIPT),
    (SECOND_DUE, RECEIPT, SECOND_RULE, SECOND_RECEIPT, DUE, RULE),
    (RULE, SECOND_RULE, SECOND_RECEIPT, RECEIPT, SECOND_DUE, DUE),
])
def test_current_funding_groups_join_by_payment_and_receipt_names_not_order(clauses):
    hub = ConversationHub(clock=lambda: NOW)
    view = request(hub, "start", question="".join(clauses))
    groups = {item["rule"]["funding_name"]["source"]: item for item in view["semantic"]["funding_timing_candidates"]}
    assert set(groups) == {"蓝桥助学", "松林资助"} and "funding_timing" not in view["semantic"]
    assert view["analysis"] is None and not view["claims"]
    assert len({candidate["candidate_id"] for candidate in groups.values()}) == 2
    expected = {"蓝桥助学": ("九榆学费", "首期款", "DOES_NOT_APPLY"), "松林资助": ("芷川器材", "押金", "APPLIES")}
    for name, group in groups.items():
        identity = {key: group[key] for key in ("candidate_id", "source_revision")}
        with pytest.raises(PermissionError):
            request(hub, OPERATION, view, **identity)
        result = request(hub, OPERATION, view, confirmed=True, **identity)
        assert result["authority"] == group["authority"] == "NONE"
        assert group["preliminary"]["status"] == result["status"]
        due = result["sources"]["deadline"]
        assert (due["payment_name"]["source"], due["payment_kind"]["source"], result["status"]) == expected[name]
        assert result["sources"]["receipt"]["funding_name"]["source"] == name
    updated = request(hub, "turn", view, text="刚才的付款日期需要重新核对。")
    assert not updated["semantic"].get("funding_timing_candidates")
    with pytest.raises(ValueError):
        request(hub, OPERATION, updated, confirmed=True, **identity)


@pytest.mark.parametrize("second", [
    SECOND_RULE + SECOND_DUE,
    SECOND_RULE + SECOND_DUE.replace("押金", "房租") + SECOND_RECEIPT,
    SECOND_RULE + SECOND_DUE + SECOND_RECEIPT + SECOND_RECEIPT.replace("12-10", "12-11"),
])
def test_unresolved_second_group_cannot_borrow_the_first_groups_evidence(second):
    view = request(ConversationHub(clock=lambda: NOW), "start", question=RULE + DUE + RECEIPT + second)
    [group] = view["semantic"]["funding_timing_candidates"]
    assert group["rule"]["funding_name"]["source"] == "蓝桥助学"


@pytest.mark.parametrize("question", [
    RULE + DUE + RECEIPT + SECOND_RULE.replace("松林资助", "蓝桥助学") + SECOND_DUE,
    RULE + DUE + RECEIPT + SECOND_RULE + SECOND_DUE + SECOND_RECEIPT + "前面的内容只是示例。",
    "根据演示记录，" + RULE + DUE + RECEIPT + SECOND_RULE + SECOND_DUE + SECOND_RECEIPT,
])
def test_conflicted_or_qualified_current_funding_bundle_does_not_project_unsupported_groups(question):
    view = request(ConversationHub(clock=lambda: NOW), "start", question=question)
    assert not view["semantic"].get("funding_timing_candidates")


def test_an_independent_group_rejects_a_sibling_ledger_receipt():
    hub = ConversationHub(clock=lambda: NOW)
    view = request(hub, "start", question=RULE + DUE + RECEIPT + SECOND_RULE + SECOND_DUE + SECOND_RECEIPT)
    view = request(hub, "update_resources", view, confirmed=True, resources={"as_of": "2026-12-12", "cash": {
        "currency": "CNY", "opening_balance": "10", "opening_date": "2026-12-01", "covered_through": "2026-12-12",
        "events": [{"id": "alpha", "kind": "actual_income", "date": "2026-12-10", "amount": "60", "source": RECEIPT},
                   {"id": "beta", "kind": "actual_income", "date": "2026-12-10", "amount": "75", "source": SECOND_RECEIPT}],
    }})
    group = next(item for item in view["semantic"]["funding_timing_candidates"] if item["rule"]["funding_name"]["source"] == "蓝桥助学")
    identity = {key: group[key] for key in ("candidate_id", "source_revision")}
    wrong = request(hub, OPERATION, view, confirmed=True, cash_event_id="beta", **identity)
    exact = request(hub, OPERATION, view, confirmed=True, cash_event_id="alpha", **identity)
    assert (wrong["status"], wrong["reason"]) == ("UNKNOWN", "RECEIPT_SOURCE_MISMATCH")
    assert exact["status"] == "DOES_NOT_APPLY" and exact["ledger_receipt"]["event_id"] == "alpha"


@pytest.mark.parametrize(("framing", "supported"), [
    ("请把这段当作例子。", False),
    ("以下转述采购组的话。", False),
    ("根据未核实的台账。", False),
    ("我需要安排本月的两项付款。", True),
])
def test_multi_source_readback_keeps_the_previous_turns_scope(framing, supported):
    hub = ConversationHub(clock=lambda: NOW)
    view = request(hub, "start", question=framing)
    view = request(hub, "turn", view, text=RULE + DUE + RECEIPT + SECOND_RULE + SECOND_DUE + SECOND_RECEIPT)
    assert bool(view["semantic"].get("funding_timing_candidates")) is supported


def test_batch_sources_reject_changed_current_and_context_turn_proofs():
    hub = ConversationHub(clock=lambda: NOW)
    view = request(hub, "start", question="我需要安排本月的两项付款。")
    view = request(hub, "turn", view, text=RULE + DUE + RECEIPT + SECOND_RULE + SECOND_DUE + SECOND_RECEIPT)
    selection = {key: view["semantic"]["funding_timing_candidates"][0][key] for key in ("candidate_id", "source_revision")}
    row = hub._sessions[view["session_id"]]
    for index, field, forged in ((0, "authority_generation", 100), (-1, "turn_index", 0),
                                 (-1, "encoding", "utf16"), (-1, "raw_sha256", "0" * 64)):
        raw = row.semantic_turns[index]["raw_turn"]
        prior = raw[field]
        raw[field] = forged
        with pytest.raises(ValueError):
            request(hub, OPERATION, view, confirmed=True, **selection)
        raw[field] = prior
    assert request(hub, OPERATION, view, confirmed=True, **selection)["status"] == "DOES_NOT_APPLY"


@pytest.mark.parametrize("earlier", [
    RECEIPT.replace("12-10", "12-09"),
    DUE.replace("12月10日", "12月09日"),
    RULE + DUE + RECEIPT.replace("12-10", "12-09"),
])
def test_earlier_conflicting_source_holds_only_its_own_payment_group(earlier):
    hub = ConversationHub(clock=lambda: NOW)
    first = request(hub, "start", question=earlier)
    view = request(hub, "turn", first, text=RULE + DUE + RECEIPT + SECOND_RULE + SECOND_DUE + SECOND_RECEIPT)
    [group] = view["semantic"]["funding_timing_candidates"]
    assert group["rule"]["funding_name"]["source"] == "松林资助"
    assert group["preliminary"]["status"] == "APPLIES"


def test_earlier_quotation_survives_an_intervening_dated_source():
    hub = ConversationHub(clock=lambda: NOW)
    first = request(hub, "start", question="以下转述采购组的话。")
    spaced = request(hub, "turn", first, text="我在2026-12-10收到了「云鹿补贴」。")
    view = request(hub, "turn", spaced, text=RULE + DUE + RECEIPT + SECOND_RULE + SECOND_DUE + SECOND_RECEIPT)
    assert not view["semantic"].get("funding_timing_candidates")
