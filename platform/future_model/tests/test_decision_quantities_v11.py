"""Author development probes for reusable quantity composition."""
from decimal import localcontext

import pytest

from psychohistory.decision_conversation import ConversationHub
from psychohistory.decision_language import interpret
from psychohistory.decision_state import Constraint


@pytest.mark.parametrize(("expression", "value"), [
    ("一小时二十分钟", "80"),
    ("三个半小时", "210"),
    ("一小时半", "90"),
    ("一小时二十分钟到两小时", "80..120"),
    ("45分钟至1小时", "45..60"),
    ("十五分三十秒", "15.5"),
])
def test_duration_composition_with_exact_anchors(expression, value):
    text = f"甲：步行{expression}。"
    output = interpret(text, compose=True)
    [claim] = [c for c in output["claims"] if c["field"] == "duration_walk"]
    assert claim["value"] == value
    [frame] = output["semantic"]["frames"]
    measure = frame["quantity_expression"]
    anchor = measure["anchor"]
    assert text[anchor["span"]["start"]:anchor["span"]["end"]] == expression
    assert measure["unit"] == "minute" and measure["authority"] == "NONE"


@pytest.mark.parametrize("expression", ["1小时2小时", "1小时-20分钟", "1小时+20分钟", "1小时61分钟"])
def test_ambiguous_groups_do_not_project(expression):
    assert not any(c["field"] == "duration_walk" for c in
                   interpret(f"甲：步行{expression}。", compose=True)["claims"])


@pytest.mark.parametrize(("clause", "expression", "field", "value", "unit"), [
    ("步行时间最多十二点五分钟", "十二点五分钟", "duration_walk_max", "12.5", "minute"),
    ("等待时间最多十二点五六分钟", "十二点五六分钟", "duration_wait_max", "12.56", "minute"),
    ("步行时间最多十点〇五分钟", "十点〇五分钟", "duration_walk_max", "10.05", "minute"),
    ("步行时间最多１２．５分钟", "１２．５分钟", "duration_walk_max", "12.5", "minute"),
    ("预算最多一百零二点五元", "一百零二点五元", "cost_max", "102.5", "yuan"),
    ("预算最多十二点五万元", "十二点五万元", "cost_max", "125000", "yuan"),
])
def test_fractional_bounds_keep_exact_value_and_spans(clause, expression, field, value, unit):
    text = "🧭。" + clause + "。"
    result = interpret(text, compose=True)
    [claim] = [item for item in result["claims"] if item["field"] == field]
    assert (claim["value"], claim["unit"], claim["operator"]) == (value, unit, "<=")
    [frame] = [item for item in result["semantic"]["frames"] if item.get("quantity_expression")]
    measure = frame["quantity_expression"]
    assert (measure["lower"], measure["upper"], measure["authority"]) == (value, value, "NONE")
    anchor = measure["anchor"]
    assert text[anchor["span"]["start"]:anchor["span"]["end"]] == anchor["source"] == expression


@pytest.mark.parametrize("token", [
    "一百二点五", "一万二点五", "五六点七", "一二点三", "十二点五点六", "十二点五．六", "负十二点五",
    "十二点点五", "十二点五点", "十二点五．", "十二点.", "零十点五", "一百零十点五", "三万点五万",
    "十二点两", "十二点俩", "二零十点五", "一亿万点五", "十２３点五",
])
def test_fractional_shorthand_and_malformed_tokens_cannot_supply_a_hard_bound(token):
    for text in (f"步行时间最多{token}分钟。", f"预算最多{token}元。"):
        result = interpret(text, compose=True)
        assert not any(item["field"] in {"duration_walk_max", "cost_max"} for item in result["claims"])
        assert all("quantity_expression" not in frame for frame in result["semantic"]["frames"])
        assert any(item["hard"] for item in result["semantic"]["obligations"])


def test_spoken_clock_and_fractional_duration_have_separate_anchors():
    text = "下午十二点五分开会。步行最多十二点五分钟。"
    result = interpret(text, compose=True)
    [clock] = [item for item in result["semantic"]["candidates"] if item["kind"] == "clock"]
    assert clock["local_time"] == "12:05" and clock["source"] == "下午十二点五分"
    [limit] = [item for item in result["claims"] if item["field"] == "duration_walk_max"]
    assert (limit["value"], limit["unit"]) == ("12.5", "minute")


@pytest.mark.parametrize("text", ["上午九点十二点零分开会。", "上午九点十二．零分开会。"])
def test_malformed_clock_minutes_do_not_become_exact_times(text):
    result = interpret(text, compose=True)
    assert not any(item["kind"] == "clock" for item in result["semantic"]["candidates"])


def test_a_duration_unit_does_not_become_a_budget_value():
    result = interpret("预算最多十二点五分钟。", compose=True)
    assert not any(item["field"] == "cost_max" for item in result["claims"])
    assert any(item["hard"] and item["reason"] == "VERIFY_CURRENCY" for item in result["semantic"]["obligations"])


def test_a_currency_suffix_is_not_inherited_over_an_unrelated_phrase():
    result = interpret("预算最多十二点五另计元。", compose=True)
    assert not any(item["field"] == "cost_max" for item in result["claims"])


@pytest.mark.parametrize("text", ["预算最多一百零二点五万元。", "预算最多1025000元。"])
def test_a_confirmed_budget_supports_the_declared_decimal_range(text):
    hub = ConversationHub()
    view = hub.start(text, release=True)
    [draft] = view["claims"]
    assert draft["value"] == "1025000" and draft["status"] == "PROVISIONAL"
    result = hub.confirm(view["session_id"], view["revision"], session_instance=view["session_instance"],
                         claim_ids=[draft["id"]])
    [limit] = result["state"]["constraints"]
    assert limit["threshold"] == "1025000" and result["claims"][0]["status"] == "USER_CONFIRMED"
    assert not result["semantic"]["blocking_obligations"]


@pytest.mark.parametrize("threshold", ["1000000000000.1", "1234567.123456789012", "0.0000000000001"])
def test_constraint_keeps_its_magnitude_precision_and_digit_limits(threshold):
    with pytest.raises(ValueError):
        Constraint(id="budget", label="费用", unit="元", operator="<=", threshold=threshold)


def test_constraint_validates_the_value_independently_of_decimal_context():
    args = {"id": "budget", "label": "费用", "unit": "元", "operator": "<="}
    with localcontext() as context:
        context.prec = 17
        with pytest.raises(ValueError, match="数值总位数不能超过18位"):
            Constraint(**args, threshold="1234567.123456789012")
        threshold = Constraint(**args, threshold="1234567.123456789010").threshold
    assert str(threshold) == "1234567.123456789010"


def test_same_projection_runs_distance_and_mass_through_the_confirmed_gate():
    hub = ConversationHub()
    result = hub.start(
        "运输距离最多1公里。包裹重量必须小于1千克。"
        "甲：运输距离900米。甲：包裹重量一公斤。"
        "乙：运输距离1公里200米。乙：包裹重量950克。", release=True,
    )
    assert result["analysis"] is None
    confirmed = hub.confirm(
        result["session_id"], result["revision"], session_instance=result["session_instance"],
        accept_context=True, claim_ids=[c["id"] for c in result["claims"] if c["status"] == "PROVISIONAL"],
        option_ids=[o["id"] for o in result["options"]],
    )
    assert {r["label"]: r["status"] for r in confirmed["analysis"]["feasibility"]} == {
        "甲": "REJECT", "乙": "REJECT",
    }
    assert {c["value"] for c in confirmed["claims"] if c["field"] == "transport_distance"} == {"900", "1200"}


def test_currency_identity_and_unresolved_conflicting_marks():
    text = "仓储报价美元120。仓储报价＄200。仓储报价人民币300欧元。"
    candidates = interpret(text, compose=True)["semantic"]["candidates"]
    assert [c["unit"] for c in candidates] == ["USD", "$", None]
    assert candidates[-1]["reading"] == "AMBIGUOUS_UNIT"
    for candidate in candidates:
        for anchor in candidate["unit_evidence"]:
            assert text[anchor["span"]["start"]:anchor["span"]["end"]] == anchor["source"]


@pytest.mark.parametrize(("factor", "expression", "canonical"), [
    ("支架承重", "2千克", ("gram", "2000", "2000")),
    ("槽底深度", "1公里200米", ("meter", "1200", "1200")),
    ("窗口持续时间", "30分钟至1小时", ("minute", "30", "60")),
])
def test_unregistered_properties_keep_a_grounded_relation(factor, expression, canonical):
    text = f"甲：{factor}为{expression}。"
    result = interpret(text, compose=True)
    [frame] = result["semantic"]["frames"]
    relation = frame["property"]
    anchor = relation["name"]
    assert anchor["source"] == text[anchor["span"]["start"]:anchor["span"]["end"]] == factor
    assert relation["relation"] == "OBSERVATION" and relation["authority"] == "NONE"
    quantity = frame["quantity_expression"]
    assert (quantity["unit"], quantity["lower"], quantity["upper"]) == canonical
    assert "native_field" not in frame


def test_explicit_but_unregistered_bound_still_requires_clarification():
    text = "支架承重必须大于两公斤。"
    result = interpret(text, compose=True)
    [frame] = result["semantic"]["frames"]
    assert frame["property"]["name"]["source"] == "支架承重"
    assert frame["property"]["relation"] == "BOUND"
    assert frame["operator"] == ">" and frame["quantity_expression"]["lower"] == "2000"
    assert result["semantic"]["unknowns"]
    assert not result["claims"]


@pytest.mark.parametrize("text", [
    "步行-20分钟", "步行负20分钟", "每周步行每天20分钟",
    "甲：步行一小时一小时", "包裹重量为10-20千米",
])
def test_unqualified_quantities_are_not_mislabeled_as_native_measurements(text):
    result = interpret(text, compose=True)
    assert not any(claim["field"] in {"duration_walk", "parcel_mass"} for claim in result["claims"])
    if "负" in text or "-20分钟" in text or "每天" in text:
        assert all("quantity_expression" not in frame for frame in result["semantic"]["frames"])


@pytest.mark.parametrize(("text", "period", "kind", "number"), [
    ("任意连续三周培训工时累计不少于18小时", "3weeks", "ROLLING_WINDOW", "18"),
    ("接下来两年储备支出不超过2000欧元", "2years", "RELATIVE_WINDOW", "2000"),
    ("每两个月维护次数为三次", "2months", "RECURRENCE", "3"),
    ("本月通勤必须在20分钟以内", "month", "CALENDAR_WINDOW", "20"),
    ("一年最多参加两次", "year", "RECURRENCE", "2"),
])
def test_counted_and_calendar_periods_keep_their_scope(text, period, kind, number):
    parsed = interpret(text, compose=True)["semantic"]
    [target] = [item for item in parsed["candidates"] if item["kind"] == "quantity" and item["value"] == number]
    assert target["period"] == period
    assert target["period_scope"]["kind"] == kind
    anchor = target["period_anchor"]
    assert anchor["source"] == text[anchor["span"]["start"]:anchor["span"]["end"]]


def test_equality_is_retained_as_an_explicit_unregistered_duty():
    text = "联轴器重量必须等于5千克。"
    result = interpret(text, compose=True)
    [frame] = result["semantic"]["frames"]
    assert frame["property"]["name"]["source"] == "联轴器重量"
    assert frame["operator"] == "=="
    assert any(item["hard"] and item["operator"] == "==" for item in result["semantic"]["obligations"])
    assert not result["claims"]


@pytest.mark.parametrize("text", [
    "甲：费用不等于500元", "甲：费用并不正好500元", "甲：费用必须等于500元",
    "甲：费用并非500元",
])
def test_legacy_money_measurements_respect_negation_and_equality_duty(text):
    result = interpret(text, compose=True)
    assert not any(claim["field"] == "cost" and claim["kind"] == "measurement" for claim in result["claims"])
