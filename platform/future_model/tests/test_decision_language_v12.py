from decimal import Decimal

import pytest

from psychohistory import decision_parser_registry as registry_module
from psychohistory.decision_conversation import ConversationHub
from psychohistory.decision_parser_registry import ParserRegistry, ParserSpec, RawTurn


def propose(text):
    registry = registry_module.compositional_registry()
    return registry.propose(RawTurn(text, "test", 1, 0, 1))[0]


def test_external_reported_coordination_cannot_become_my_budget():
    hub = ConversationHub()
    initial = hub.start("我想在「方案甲」和「方案乙」之间选一个。方案甲费用为二百五十元。方案乙费用为三百五十元。",
                        release=True)
    text = "馆员提到，等待至多两分钟，而且费用不到一百元，但我的实际预算不能超过三百元。"
    preview = hub.turn(initial["session_id"], initial["revision"], text, session_instance=initial["session_instance"])
    [budget] = [item for item in preview["claims"] if item["field"] == "cost_max"]
    assert budget["source"] == "但我的实际预算不能超过三百元" and budget["value"] == "300"
    turn = preview["semantic"]["turns"][-1]
    scope = {edge["target"]["source"]: edge["actor"]["source"] for edge in turn["relations"]
             if edge["kind"] == "attribution"}
    assert scope == {"等待至多两分钟": "馆员", "而且费用不到一百元": "馆员"}
    assert not any(item["hard"] and item["source"] in scope for item in turn["obligations"])
    assert preview["analysis"] is None
    verified = hub.confirm(preview["session_id"], preview["revision"], accept_context=True,
                           claim_ids=[item["id"] for item in preview["claims"]],
                           option_ids=[item["id"] for item in preview["options"]],
                           session_instance=preview["session_instance"])
    assert [item["status"] for item in verified["analysis"]["feasibility"]] == ["ACCEPT", "REJECT"]
    assert [item["threshold"] for item in verified["state"]["constraints"]] == ["300"]


def test_external_report_does_not_declare_options_and_direct_contrast_preserves_anchors():
    hub = ConversationHub()
    reported = "巡展手册指出：外借预算最多二百元。场务提到，方案丙：预算最多二百元，方案丁：预算最多三百元。"
    view = hub.start(reported, release=True)
    assert not {"巡展手册指出", "方案丙", "方案丁"}.intersection(option["label"] for option in view["options"])
    text = "场务提到，方案丙和方案丁都没准备好，但我想在「方案甲」和「方案乙」之间选一个。"
    view = hub.start(text, release=True)
    assert [option["label"] for option in view["options"]] == ["方案甲", "方案乙"]
    [declaration] = view["semantic"]["turns"][-1]["option_declarations"]
    assert declaration["authority"] == "NONE"
    assert declaration["declaration"]["source"] == "我想在「方案甲」和「方案乙」之间选一个"
    for anchor in declaration["options"]:
        assert text[anchor["span"]["start"]:anchor["span"]["end"]] == anchor["source"]


@pytest.mark.parametrize(("report", "speaker"), [
    ("馆员提到费用最多一百元。", "馆员"),
    ("馆员提到：\n费用最多一百元\n等待时间必须低于两分钟。", "馆员"),
    ("馆员提到，预算100元以内或者可以借用礼堂。", "馆员"),
    ("馆员提到，'费用最多一百元，我的实际预算不能超过三百元'。", "馆员"),
    ("Alex Chen提到，方案丙：预算最多二百元，方案丁：预算最多三百元。", "Alex Chen"),
])
def test_report_scope_crosses_explicit_complement_boundaries(report, speaker):
    from psychohistory.decision_language import interpret

    reading = interpret(report, compose=True)
    assert not reading["options"] and not reading["claims"]
    assert not any(item["hard"] for item in reading["semantic"]["obligations"])
    assert any(edge["actor"]["source"] == speaker and edge.get("scope") == "REPORTED_COMPLEMENT"
               for edge in reading["semantic"]["relations"] if edge["kind"] == "attribution")


def test_reports_preserve_first_person_subject_and_secondary_history_gate():
    hub = ConversationHub()
    view = hub.start("我想在「方案甲」和「方案乙」之间选一个。", release=True)

    def say(text):
        return hub.turn(view["session_id"], view["revision"], text, session_instance=view["session_instance"])

    view = say("馆员提到：“先记一项。方案甲本月预算是100元。方案乙本月预算是200元。”")
    assert not any(item["field"] == "historical_budget" for item in view["claims"])
    short_reply = say("对。")
    assert short_reply["claims"] == view["claims"]
    view = short_reply
    view = say("方案甲本月预算是300元。")
    [history] = [item for item in view["claims"] if item["field"] == "historical_budget"]
    assert history["value"] == "300" and history["status"] == "PROVISIONAL"
    for text in ("我上午提到，预算不能超过三百元。", "我明确提到，预算不能超过三百元。",
                 "我之前已经提到，预算不能超过三百元。",
                 "馆员提到，费用最多一百元，我要求预算不能超过三百元。"):
        trial = hub.start(text, release=True)
        assert [item["value"] for item in trial["claims"] if item["field"] == "cost_max"] == ["300"]


@pytest.mark.parametrize(("metric", "field", "unit", "readings", "first", "current"), [
    ("运输距离", "transport_distance_max", "meter", ("1.1米", "1.3米"), "一米二", "一米四"),
    ("包裹重量", "parcel_mass_max", "gram", ("1400克", "1650克"), "一公斤六", "一公斤七"),
])
def test_unit_tail_requires_visible_full_source_and_recomputes_exact_bounds(metric, field, unit, readings, first, current):
    from psychohistory.decision_conversation_api import invoke

    hub = ConversationHub()

    def call(action, view=None, **request):
        if view:
            request.update({key: view[key] for key in ("session_id", "session_instance", "revision")})
        return invoke(hub, action, request, release=True)

    initial = call("start", question=("我想在「方案甲」和「方案乙」之间选一个。"
                    f"方案甲：{metric}{readings[0]}。方案乙：{metric}{readings[1]}。{metric}不能超过{first}。"))
    [bound] = [item for item in initial["claims"] if item["field"] == field]
    assert bound["unit"] == unit and first in bound["source"]
    assert initial["analysis"] is None
    confirmed = call("confirm", initial, accept_context=True, claim_ids=[item["id"] for item in initial["claims"]],
                     option_ids=[item["id"] for item in initial["options"]])
    assert [item["status"] for item in confirmed["analysis"]["feasibility"]] == ["ACCEPT", "REJECT"]
    malformed = "1.0米2" if unit == "meter" else "1.0公斤6"
    confirmed = call("turn", confirmed, text=f"{metric}上限改为{malformed}。")
    assert confirmed["analysis"] is None and not any(item["kind"] == "revision" for item in confirmed["claims"])
    punctuation = "." if unit == "meter" else "。"
    preview = call("turn", confirmed, text=f"{metric}上限改为{current}{punctuation}")
    assert preview["analysis"] is None
    [replacement] = [item for item in preview["claims"] if item["kind"] == "revision"]
    assert replacement["prior_ids"] == [bound["id"]] and replacement["unit"] == unit
    assert replacement["metadata"]["revision_binding"]["prior_claim_id"] == bound["id"]
    final = call("confirm", preview, accept_context=True,
                 corrections=[{"claim_id": replacement["id"], "supersedes": bound["id"]}])
    assert [item["status"] for item in final["analysis"]["feasibility"]] == ["ACCEPT", "ACCEPT"]


@pytest.mark.parametrize(("metric", "quantity"), [
    ("运输距离", "1.0米2"), ("运输距离", "一点零米二"), ("包裹重量", "1.0公斤6"),
    ("包裹重量", "一克二"), ("运输距离", "四毫米二"), ("预算", "300欧元5"),
])
def test_unqualified_unit_tail_cannot_mint_a_bound(metric, quantity):
    from psychohistory.decision_language import interpret

    reading = interpret(f"{metric}不能超过{quantity}。", compose=True)
    assert not reading["claims"]
    [candidate] = [item for item in reading["semantic"]["candidates"] if item["kind"] == "quantity"]
    assert (candidate["source"], candidate["reading"], candidate["value"]) == (quantity, "UNQUALIFIED_UNIT_TAIL", None)


def test_unit_tail_before_ascii_period_retains_the_exact_threshold():
    from psychohistory.decision_language import interpret

    [bound] = interpret("运输距离不得超过1米2.", compose=True)["claims"]
    assert (bound["operator"], bound["value"], bound["unit"]) == ("<=", "1.2", "meter")


@pytest.mark.parametrize(("metric", "unit", "required", "threshold", "observations"), [
    ("运输距离", "meter", "三米半", "3.5", ("三米半", "3.6米")),
    ("包裹重量", "gram", "二公斤半", "2500", ("二公斤半", "2600克")),
])
def test_written_half_measures_at_the_exact_hard_boundary(metric, unit, required, threshold, observations):
    hub = ConversationHub()
    view = hub.start("我想在「方案甲」和「方案乙」之间选一个。"
                     f"方案甲：{metric}{observations[0]}。方案乙：{metric}{observations[1]}。{metric}不能超过{required}。",
                     release=True)
    [bound] = [item for item in view["claims"] if item["kind"] == "constraint"]
    assert (bound["value"], bound["unit"], bound["operator"]) == (threshold, unit, "<=")
    assert view["analysis"] is None
    checked = hub.confirm(view["session_id"], view["revision"], claim_ids=[item["id"] for item in view["claims"]],
                          option_ids=[item["id"] for item in view["options"]], accept_context=True,
                          session_instance=view["session_instance"])
    assert [item["status"] for item in checked["analysis"]["feasibility"]] == ["ACCEPT", "REJECT"]


def test_named_volume_measurement_reuses_exact_subunit_conversion():
    from psychohistory.decision_conversation_api import invoke

    hub = ConversationHub()
    origin = "记录「储液罐」的「容量」为一升五百毫升。"
    view = invoke(hub, "start", {"question": origin}, release=True)
    [first] = [item for item in view["claims"] if item["field"] == "open_quantity:容量"]
    assert (first["value"], first["unit"], first["status"]) == ("1.5", "liter", "PROVISIONAL")
    def bind(row):
        return {key: row[key] for key in ("session_id", "session_instance", "revision")}
    view = invoke(hub, "confirm", {**bind(view), "claim_ids": [first["id"]]}, release=True)
    view = invoke(hub, "turn", {**bind(view), "text": "把「储液罐」的「容量」改为二升半。"}, release=True)
    [draft] = [item for item in view["claims"] if item["kind"] == "revision"]
    assert (draft["value"], draft["unit"], draft["prior_ids"]) == ("2.5", "liter", [first["id"]])
    view = invoke(hub, "confirm", {**bind(view), "corrections": [{"claim_id": draft["id"], "supersedes": first["id"]}]},
                  release=True)
    assert [item["status"] for item in view["claims"]] == ["SUPERSEDED", "USER_CONFIRMED"]


@pytest.mark.parametrize("text", ["一升职就离职。", "方案一升级时审批。", "一升温就启动。", "最多三升入决赛。"])
def test_liter_requires_an_actual_measurement_boundary(text):
    from psychohistory.decision_language import interpret

    reading = interpret(text, compose=True)
    assert not any(item.get("unit") == "liter" for item in reading["semantic"]["candidates"])


def test_half_noun_does_not_extend_an_hour_measure():
    from psychohistory.decision_language import interpret

    reading = interpret("活动时长最多九小时半数另计。", compose=True)
    [expression] = [frame["quantity_expression"] for frame in reading["semantic"]["frames"] if frame.get("quantity_expression")]
    assert expression["lower"] == "540" and expression["anchor"]["source"] == "九小时"


def test_dimensional_nominal_completion_preserves_local_subject_and_question():
    from pathlib import Path
    from psychohistory.decision_structured_language import load_candidate

    path = Path(__file__).resolve().parents[1] / "models/v15_dimension_fusion_zh.json"
    digest = "6bf307ab3df3d98f9b14fa52f9cdacf339fef63ba1e45eb58613358ab35ac614"
    model = load_candidate(path, digest)
    for text in ("请核对备用罐的容量最多一升半。", "排程表注明备用罐的容量最多一升半。",
                 "在仓库里备用罐的容量最多一升半。", "我想知道备用罐的容量是不是最多一升半？"):
        [candidate] = model.parse(RawTurn(text, "dimension", 1, 0, 1))
        assert candidate["parts"]["subject"]["source"] == "备用罐"
        assert candidate["parts"]["metric"]["source"] == "容量"


@pytest.mark.parametrize(("separator", "folded"), [("", True), ("。", False), ("\n", False), ("，", False)])
def test_counted_window_requires_a_contiguous_governed_frame(separator, folded):
    from psychohistory.decision_scope_boundaries import compose_scope_boundaries

    text = f"往后两周{separator}方亭社的经费为三百元"

    def anchor(source):
        start = text.index(source)
        return {"source": source, "start": start, "end": start + len(source)}

    period = {**anchor("往后两周"), "kind": "none", "reading": "direct", "scopes": [],
              "parts": {"metric": anchor("往后"), "quantity": anchor("两周")}}
    statement = {**anchor("方亭社的经费为三百元"), "kind": "measurement", "reading": "direct", "scopes": [],
                 "parts": {"subject": anchor("方亭社"), "metric": anchor("经费"),
                           "operator": anchor("为"), "quantity": anchor("三百元")}}
    result = compose_scope_boundaries(text, [period, statement])
    if folded:
        assert len(result) == 1 and result[0]["parts"] == statement["parts"]
        assert result[0]["scopes"] == [{"kind": "time", **anchor("往后两周")}]
    else:
        assert result == [period, statement]


@pytest.mark.parametrize("text", [
    "未来三天半后乙组的清洁费可能是六十元。",
    "未来三天期满后乙组的清洁费可能是六十元。",
    "未来三天 乙组将告诉我清洁费可能是六十元。",
    "从周六前台组的设备租金最多两百元。",
    "从周六后台组的设备租金最多两百元。",
    "舞美主任说，撤场后勤组的设备租金最多两百元。",
    "工程员说，验收后勤组的设备租金最多两百元。",
    "从周五下午班组的设备租金最多两百元。",
    "从周五晚上班组的设备租金最多两百元。",
    "从周五夜间班组的设备租金最多两百元。",
])
def test_temporal_composition_preserves_unresolved_window_and_nominal_boundaries(text):
    from pathlib import Path
    from psychohistory.decision_structured_language import load_candidate

    directory = Path(__file__).resolve().parents[1] / "models"
    prior = load_candidate(directory / "v15_dimension_fusion_zh.json",
                           "6bf307ab3df3d98f9b14fa52f9cdacf339fef63ba1e45eb58613358ab35ac614")
    current = load_candidate(directory / "v15_temporal_fusion_zh.json",
                             "b058fad853dba31dda8d1a6341ec22290e0d60991396a49f1119a21772e9c017")
    raw = RawTurn(text, "temporal", 1, 0, 1)
    assert current.parse(raw) == prior.parse(raw)


@pytest.mark.parametrize("text", [
    "我并不认为等待时间低过十分钟我不去。",
    "你要是以为等待时间低过十分钟我不去，那就理解错了。",
    "排队时间低过十分钟我不去，除非天气很冷。",
    "场务说，预算最多得超过十元。",
    "示例「排队时间低过十分钟我不去」。",
    "误以为预算最多得超过十元。",
    "价格必须超过三百元否则我不买。",
    "报价低于三百元不然我不买。",
    "维修费超过五百元我才不签。",
    "比如价格超过三百元我不买。",
    "有人传言价格超过三百元我不买。",
    "价格超过三百元我不买。其实这个规则只适用于红色车。",
    "排队时间低过十分钟我不去。这个说法当然不是真的。",
    "以下只是示例。等待时间至少得多过十分钟。",
    "预算上限必须高于六十元。",
    "检修费用上限要低过三百元。",
    "等候不能至少得少过十分钟。",
    "模拟对话：价格超过三百元我不买。",
    "小周写道价格超过三百元我不买。",
    "租红车的时候，费用超过三百元我不租。",
    "租红车的时候费用超过三百元我不租。",
    "去年这家店价格超过三百元我不买。",
    "演示：价格超过三百元我不买。",
    "练习题：价格超过三百元我不买。",
    "从前价格超过三百元我不买。",
])
def test_comparison_composition_preserves_unresolved_discourse_scope(text):
    from pathlib import Path
    from psychohistory.decision_structured_language import load_candidate

    directory = Path(__file__).resolve().parents[1] / "models"
    prior = load_candidate(directory / "v15_temporal_fusion_zh.json",
                           "b058fad853dba31dda8d1a6341ec22290e0d60991396a49f1119a21772e9c017")
    current = load_candidate(directory / "v15_comparison_fusion_zh.json",
                             "a783b36e4c1cfc86f985667f88dd7b20cb9cbc0ecfb4ce742aac8dae5d2b82d4")
    raw = RawTurn(text, "comparison", 1, 0, 1)
    assert current.parse(raw) == prior.parse(raw)


def test_exact_frame_keeps_rational_duration_without_decimal_rounding():
    from psychohistory.decision_structured_language import hypotheses

    text = "检测时间为一分十秒到一分二十秒。"
    assert not hypotheses(text, qualify_unit_tails=True, extended_dimensions=True)
    [frame] = hypotheses(text, qualify_unit_tails=True, extended_dimensions=True, complete_quantity_frames=True)
    assert frame.parts["quantity"]["source"] == "一分十秒到一分二十秒"
    assert frame.quantity["unit"] == "minute" and frame.quantity["lower"] is None and frame.quantity["upper"] is None
    assert frame.quantity["rational_bounds"] == {"lower": [7, 6], "upper": [4, 3]}


@pytest.mark.parametrize(("text", "quantity", "metric", "operator", "postfix"), [
    ("灯塔巡检路程以四公里半封顶。", "四公里半", "灯塔巡检路程", "以", "封顶"),
    ("巡检距离以三公里半就是上限。", "三公里半", "巡检距离", "以", "就是上限"),
    ("中继箱的电缆长度以一米半作为下限。", "一米半", "电缆长度", "以", "作为下限"),
    ("车站检票间歇至少得有七十秒。", "七十秒", "车站检票间歇", "至少得有", None),
    ("冷却时间最低必须达到七十秒。", "七十秒", "冷却时间", "最低必须达到", None),
    ("以四公里半封顶。", "四公里半", None, "以", "封顶"),
])
def test_exact_frame_binds_both_comparison_sides_without_truncating_the_value(text, quantity, metric, operator, postfix):
    from psychohistory.decision_quantity_roles import complete_quantity_roles
    from psychohistory.decision_structured_language import hypotheses

    [frame] = hypotheses(text, qualify_unit_tails=True, extended_dimensions=True, complete_quantity_frames=True)
    output = complete_quantity_roles(text, frame.candidate(frame.cue, frame.scope))
    parts = output["parts"]
    assert parts["quantity"]["source"] == quantity and (parts.get("metric") or {}).get("source") == metric
    assert parts["operator"]["source"] == operator
    assert (parts.get("postfix_operator") or {}).get("source") == postfix


@pytest.mark.parametrize("text", [
    "演示：冷却时间必须大于七十秒。", "小周写道冷却时间必须大于七十秒。", "台词：「冷却时间必须大于七十秒。」",
    "冷却时间必须大于七十秒。只是举个例子。", "冷却时间必须大于七十秒，这个数还没有核实。",
    "停机的时候，冷却时间必须大于七十秒。",
    "停机的时候冷却时间必须大于七十秒。", "冷却时间必须大于七十秒这只是个例子。",
    "冷却时间必须大于七十秒纯属举例。",
    "冷却时间至少要有七十秒是例子。", "冷却时间至少要有七十秒是个例子。",
])
def test_exact_rational_proposals_do_not_promote_unqualified_sources(text):
    from pathlib import Path
    from psychohistory.decision_parser_registry import _ground
    from psychohistory.decision_structured_language import HARD, load_candidate

    directory = Path(__file__).resolve().parents[1] / "models"
    model = load_candidate(directory / "v15_exact_quantity_fusion_zh.json",
                           "49b1424718e9a314b91edbee2b87bf593f97cde48a8352f7286b5501daeeb3c4")
    results = _ground(text, model.parse(RawTurn(text, "qualified-exact", 1, 0, 1)))
    [matched] = [item for item in results if item["parts"]["quantity"]["source"] == "七十秒"]
    assert matched["kind"] not in HARD
    assert matched["exact_quantity"] == {"unit": "minute", "bounds": {"lower": ["7", "6"], "upper": ["7", "6"]}}


@pytest.mark.parametrize(("text", "condition"), [
    ("路程按三公里半封顶，前提是路况正常。", "前提是路况正常"),
    ("冷却时间必须大于七十秒。仅限设备空转时。", "仅限设备空转时"),
])
def test_exact_quantity_preserves_an_anchored_trailing_condition(text, condition):
    from pathlib import Path
    from psychohistory.decision_parser_registry import _ground
    from psychohistory.decision_structured_language import load_candidate

    path = Path(__file__).resolve().parents[1] / "models/v15_exact_quantity_fusion_zh.json"
    model = load_candidate(path, "49b1424718e9a314b91edbee2b87bf593f97cde48a8352f7286b5501daeeb3c4")
    raw = RawTurn(text, "qualified-exact", 1, 0, 1)
    [result] = _ground(raw.text, model.parse(raw))
    assert result["reading"] == "conditional"
    assert {item["source"] for item in result["scopes"] if item["kind"] == "guard"} == {condition}


@pytest.mark.parametrize(("text", "quantity", "kind"), [
    ("冷却时间为六十到七十秒，预算最多一百元。", "六十到七十秒", "measurement"),
    ("冷却时间必须大于七十秒，另外预算最多一百元。", "七十秒", "lower_strict"),
])
def test_exact_time_coexists_with_an_independent_budget(text, quantity, kind):
    from pathlib import Path
    from psychohistory.decision_parser_registry import _ground
    from psychohistory.decision_structured_language import load_candidate

    path = Path(__file__).resolve().parents[1] / "models/v15_exact_quantity_fusion_zh.json"
    model = load_candidate(path, "49b1424718e9a314b91edbee2b87bf593f97cde48a8352f7286b5501daeeb3c4")
    raw = RawTurn(text, "qualified-exact", 1, 0, 1)
    readings = _ground(text, model.parse(raw))
    assert [(row["parts"]["quantity"]["source"], row["kind"], row["reading"]) for row in readings] == [
        (quantity, kind, "direct"), ("一百元", "upper_inclusive", "direct"),
    ]


def test_rational_wire_coefficients_above_browser_integer_precision_are_strings():
    from fractions import Fraction
    from psychohistory.decision_parser_registry import _ground
    from psychohistory.decision_structured_language import hypotheses

    text = "校准时间为1234567890.12345678秒。"
    [frame] = hypotheses(text, complete_quantity_frames=True)
    [result] = _ground(text, [frame.candidate(frame.cue, frame.scope)])
    bounds = result["exact_quantity"]["bounds"]
    assert bounds["lower"] == bounds["upper"] == ["20576131502057613", "1000000000"]
    assert Fraction(*map(int, bounds["lower"])) == Fraction("1234567890.12345678") / 60


@pytest.fixture
def civil_clock_model():
    from pathlib import Path
    from psychohistory.decision_structured_language import load_candidate

    path = Path(__file__).resolve().parents[1] / "models/v15_civil_time_fusion_zh.json"
    return load_candidate(path, "9417bc84bc41b3ba7f35058d110e187bbb28ff422159da16956a5d44874008e4")


@pytest.mark.parametrize(("source", "kind", "reading", "values"), [
    ("温室配电间的断电时间真的到十点吗？", "none", "question", ["10:00", "22:00"]),
    ("器件室的开放时刻为下午10:30。", "measurement", "direct", ["22:30"]),
    ("会务组的停止接待时间为晚上十二点。", "measurement", "direct", ["00:00"]),
    ("器件室的开放时间为07:30。", "measurement", "direct", ["07:30"]),
    ("器件室的开放时间为7:30。", "measurement", "direct", ["07:30", "19:30"]),
    ("器件室的开放时间为下午15:30。", "measurement", "direct", ["15:30"]),
    ("明天早上开放时间为七点半。", "measurement", "direct", ["07:30"]),
    ("晚上开放时间为七点半。", "measurement", "direct", ["19:30"]),
    ("晚上，开放时间为七点半。", "measurement", "direct", ["19:30"]),
    ("两天后，开放时间为07:30。", "measurement", "direct", ["07:30"]),
    ("电池的充电开始时间为07:30。", "measurement", "direct", ["07:30"]),
    ("教研组的会议时间为07:30。", "measurement", "direct", ["07:30"]),
    ("员工的下班时间为18:00。", "measurement", "direct", ["18:00"]),
    ("接班的时刻改到九点。", "revision", "direct", ["09:00", "21:00"]),
    ("器件室的开放时刻必须为下午三点。", "none", "unknown", ["15:00"]),
    ("开门时刻为下午十点。仅作演示。", "none", "unknown", ["22:00"]),
    ("运营专员称。开门时刻为下午十点。", "none", "reported", ["22:00"]),
    ("开门时刻为下午十点，前提是进行保养。", "measurement", "conditional", ["22:00"]),
])
def test_event_log_clock_representation_is_separate_from_duration(civil_clock_model, source, kind, reading, values):
    from psychohistory.decision_parser_registry import _ground

    [item] = [item for item in _ground(source, civil_clock_model.parse(RawTurn(source, "civil", 1, 0, 1)))
              if "civil_time" in item]
    assert (item["kind"], item["reading"]) == (kind, reading)
    assert item["civil_time"] == {"local_times": values, "calendar_resolution": "UNKNOWN"}
    assert "exact_quantity" not in item
    for role in item["parts"].values():
        span = role["span"]
        assert source[span["start"]:span["end"]] == role["source"]
    if reading == "question":
        assert item["parts"]["subject"]["source"] == "温室配电间"
        assert item["parts"]["metric"]["source"] == "断电时间"


@pytest.mark.parametrize("source", [
    "器件室的开放时间为上午十五点。", "器件室的开放时刻为下午零点。", "剧场的座位配比为07:30。",
    "通勤时间为七十一秒。", "最终分数是十点五。", "步行时间超过十点。",
    "仪器的倒计时时间为07:30。", "仪器的反应时间为07:30。", "设备的延迟时间为07:30。",
    "到场所需的时间为7:30。", "电池的充电时间为07:30。",
    "片段的总运行时间为7:30。", "行程结束到出发的间隔时间为17:30。",
    "房间的累计开放时间为07:30。", "设备的启动等待时间为04:20。", "装置的开门延迟时间为04:20。",
    "昨天下午，档案室的开门时间为08:30。",
])
def test_civil_time_abstains_on_conflicting_or_non_event_dimensions(civil_clock_model, source):
    assert all("civil_time" not in item for item in civil_clock_model.parse(RawTurn(source, "civil", 1, 0, 1)))


def test_civil_clock_keeps_date_and_guard_without_inheriting_an_else_polarity(civil_clock_model):
    from psychohistory.decision_parser_registry import _ground

    source = "如果设备完好，明天早上开放时间为七点半，否则开门时间为08:00。"
    [item] = [item for item in _ground(source, civil_clock_model.parse(RawTurn(source, "civil-conditional", 1, 0, 1)))
              if "civil_time" in item]
    assert item["civil_time"] == {"local_times": ["07:30"], "calendar_resolution": "UNKNOWN"}
    assert item["parts"]["metric"]["source"] == "开放时间"
    assert {item["kind"]: item["source"] for item in item["scopes"]} == {"guard": "如果设备完好", "time": "明天早上"}


@pytest.mark.parametrize("source,date", [
    ("第二天的开门时间为07:30，对吗？", "第二天"), ("周一的开门时间为07:30。是真的吗？", "周一"),
])
def test_civil_clock_separates_ordinal_day_and_following_confirmation_question(civil_clock_model, source, date):
    from psychohistory.decision_parser_registry import _ground

    [item] = [item for item in _ground(source, civil_clock_model.parse(RawTurn(source, "civil", 1, 0, 1)))
              if "civil_time" in item]
    assert (item["kind"], item["reading"]) == ("none", "question")
    assert item["parts"]["metric"]["source"] == "开门时间"
    assert not item["parts"].get("subject")
    assert next(node["source"] for node in item["scopes"] if node["kind"] == "time") == date


@pytest.mark.parametrize("lead", ["早上？", "昨天下午？"])
def test_civil_time_does_not_narrow_a_later_clock_from_a_preceding_question(civil_clock_model, lead):
    text = lead + "开放时间为七点半。"
    [item] = [item for item in civil_clock_model.parse(RawTurn(text, "civil", 1, 0, 1)) if "civil_time" in item]
    assert item["civil_time"]["local_times"] == ["07:30", "19:30"]
    assert not any(scope["kind"] == "time" for scope in item["scopes"])


@pytest.fixture
def relational_predicate_model():
    from pathlib import Path
    from psychohistory.decision_structured_language import load_candidate

    model = Path(__file__).resolve().parents[1] / "models/v15_relational_predicate_fusion_zh.json"
    return load_candidate(model, "c538ca9de573345578902f92f2ba4836ff6c369e4f94b25af478b10b825c8756")


@pytest.mark.parametrize(("text", "quantity", "predicate", "evaluation", "guard"), [
    ("运输距离若能保持三米半更称心。", "三米半", "若能保持", "更称心", None),
    ("核验人数能有四个人就更合意。", "四个人", "能有", "就更合意", None),
    ("如果场地开放，等待时长若能有十四分钟就更称心。", "十四分钟", "若能有", "就更称心", "如果场地开放"),
])
def test_desirability_retains_complete_quantity_and_independent_condition(relational_predicate_model, text, quantity,
                                                                         predicate, evaluation, guard):
    from psychohistory.decision_parser_registry import _ground

    [item] = _ground(text, relational_predicate_model.parse(RawTurn(text, "predicate", 1, 0, 1)))
    assert item["kind"] == "preference" and item["reading"] == ("conditional" if guard else "direct")
    assert [item["parts"][role]["source"] for role in ("quantity", "operator", "modal")] == [quantity, predicate, evaluation]
    assert [scope["source"] for scope in item["scopes"] if scope["kind"] == "guard"] == ([guard] if guard else [])
    assert "negation" not in item["parts"]


def test_postposed_correction_preserves_subject_and_revision_target(relational_predicate_model):
    from psychohistory.decision_parser_registry import _ground

    text = "一百五十秒才是光谱仪的重新校正后的冷却时长。"
    [item] = _ground(text, relational_predicate_model.parse(RawTurn(text, "predicate", 1, 0, 1)))
    assert (item["kind"], item["reading"]) == ("revision", "direct")
    assert {role: item["parts"][role]["source"] for role in ("quantity", "operator", "revision_marker", "revision_target",
                                                           "subject", "metric")} == {
        "quantity": "一百五十秒", "operator": "才是", "revision_marker": "重新校正后的", "revision_target": "冷却时长",
        "subject": "光谱仪", "metric": "冷却时长",
    }


@pytest.mark.parametrize(("text", "forbidden"), [
    ("前台说，等待时间若能有十一秒更理想。", "preference"),
    ("等待时间不能有十分钟才更合意。", "preference"),
    ("等待时间若能有十分钟会更好吗？", "preference"),
    ("她回复，等待时间若能有十分钟更称心。", "preference"),
    ("有人讲，等待时间若能有十分钟更称心。", "preference"),
    ("等候时长也许若能有十分钟更称心。", "preference"),
    ("如果包间不开，我不接受等候时长若能有十分钟更称心。", "preference"),
    ("等候时长若能有十分钟更称心，小李的原话。", "preference"),
    ("假设等待时间若能有十分钟更称心。", "preference"),
    ("假设一下，等待时间若能有十分钟更称心。", "preference"),
    ("仅在包间开放时，等候时长若能有十分钟更称心。", "preference"),
    ("主持人反馈等候时长若能有十分钟更称心。", "preference"),
    ("三米是更正前的运输距离。", "revision"),
    ("六十秒不是修正后的等待时间。", "revision"),
    ("你确认九十秒是校正后的排队时间吗？", "revision"),
    ("仅作演示。六十秒是修正后的等待时间。", "revision"),
    ("六十秒是修正后的等待时间。这只是示例。", "revision"),
    ("原文写着九十秒是校正后的排队时间。", "revision"),
    ("想象一下九十秒是修正后的等待时间。", "revision"),
    ("九十秒是校正后的排队时间已经作废。", "revision"),
    ("九十秒是校正后的排队时间但仍未核实。", "revision"),
    ("九十秒是修订后的方案里规定的等待时间。", "revision"),
    ("九十秒是修正后的样本的测量时间。", "revision"),
    ("不是九十秒是修正后的等待时间。", "revision"),
    ("我不同意九十秒是校正后的排队时间。", "revision"),
    ("九十秒就是修正后的值。", "revision"),
    ("九十秒是校正后的排队时间吧。", "revision"),
    ("九十秒是修正后的版本里第一阶段。", "revision"),
    ("九十秒是校正后的排队时间，前台这样讲。", "revision"),
])
def test_source_qualification_prevents_positive_role_upgrade(relational_predicate_model, text, forbidden):
    assert all(item["kind"] != forbidden for item in relational_predicate_model.parse(RawTurn(text, "predicate", 1, 0, 1)))


def test_raw_duration_seconds_and_minutes_recompute_the_same_exact_gate(tmp_path):
    from psychohistory.decision_conversation_api import invoke
    from psychohistory.decision_records import DecisionRecords

    records = DecisionRecords(tmp_path / "duration")
    hub = ConversationHub(records=records)

    def call(action, view=None, **request):
        if view:
            request.update({key: view[key] for key in ("session_id", "session_instance", "revision")})
        return invoke(hub, action, request, release=True)

    question = ("我想在「方案甲」「方案乙」和「方案丙」之间选一个。"
                "方案甲：等待时长1.15分钟。方案乙：等待时长一分十秒。方案丙：等待时长七十一秒。"
                "等待时长必须超过七十秒。")
    preview = call("start", question=question)
    bound, = [item for item in preview["claims"] if item["field"] == "duration_wait_min"]
    assert (bound["value"], bound["unit"], bound["source"], bound["status"]) == (
        "70", "second", "等待时长必须超过七十秒", "PROVISIONAL",
    )
    assert preview["analysis"] is None
    settled = call("confirm", preview, accept_context=True, claim_ids=[item["id"] for item in preview["claims"]],
                   option_ids=[item["id"] for item in preview["options"]])
    constraints = settled["state"]["constraints"]
    assert [(item["unit"], item["threshold"]) for item in constraints] == [("秒", "70")]
    assert [row["status"] for row in settled["analysis"]["feasibility"]] == ["REJECT", "REJECT", "ACCEPT"]
    preview = call("turn", settled, text="等待下限改为1.15分钟。")
    revision, = [item for item in preview["claims"] if item["kind"] == "revision"]
    assert (revision["value"], revision["unit"], revision["operator"], revision["prior_ids"]) == (
        "1.15", "minute", ">", [bound["id"]],
    )
    assert preview["analysis"] is None
    settled = call("confirm", preview, accept_context=True, corrections=[{"claim_id": revision["id"],
                                                                           "supersedes": bound["id"]}])
    assert [row["status"] for row in settled["analysis"]["feasibility"]] == ["REJECT", "ACCEPT", "ACCEPT"]
    assert [(item["unit"], Decimal(item["threshold"])) for item in settled["state"]["constraints"]] == [("秒", 69)]
    epoch = records.grant()["epoch"]
    saved = call("save", settled, epoch=epoch, save_confirmed=True)
    snapshot, = DecisionRecords(records.root).get(epoch, saved["decision_id"])["snapshots"]
    history = {item["id"]: item for item in snapshot["analysis"]["conversation"]["evidence_history"]}
    assert history[bound["id"]]["status"] == "SUPERSEDED" and history[bound["id"]]["unit"] == "second"
    assert history[revision["id"]]["status"] == "USER_CONFIRMED" and history[revision["id"]]["unit"] == "minute"


@pytest.mark.parametrize("source", [
    "馆员提到，等待时长必须超过七十秒。", "如果下雨，通勤时间必须超过七十秒。",
    "等待时长必须超过七十秒是例子。", "等待时长必须超过七十秒。仅限设备空转时。",
    "等待时长必须超过七十秒。这不过是个例子。", "等待时长必须超过七十秒。这是馆员说的。",
    "等待时长必须超过七十秒。仅作演示。", "等待时长必须超过七十秒。如果下雨的话。",
    "等待下限改为1.15分钟。仅限设备空转时。", "单次时长必须在每周七十秒以内。",
    "等待时长必须超过七十秒。这只是个猜测。", "等待时长必须超过七十秒。只是个例子。",
    "等待时长必须超过七十秒。这只是举个例子。", "等待时长必须超过七十秒。这个数还没有核实。",
    "等待时长必须超过七十秒。此值仅限设备空转时。", "等待时长必须超过七十秒。仅设备空转时适用。",
    "等待时长必须超过七十秒。仅限设备空转。", "等待时长必须超过七十秒。停机时才适用。",
    "等待时长必须超过七十秒。不是我定的。", "等待时长必须超过七十秒。该阈值是别人要求的。",
    "等待时长必须超过七十秒。这条暂时作废。", "等待时长必须超过七十秒。这个数字别当真。",
    "等待时长必须超过七十秒。这条数据只是猜的。",
    "等待时长必须超过七十秒。这只是个例子，请不要采用。", "等待时长必须超过七十秒。仅限设备空转时，预算最多三百元。",
    "我举个例子。等待时长必须超过七十秒。", "仅作演示。等待时长必须超过七十秒。",
    "馆员说。等待时长必须超过七十秒。", "据我所知。等待时长必须超过七十秒。",
    "如果下雨。等待时长必须超过七十秒。",
    "通勤时间必须在七点前。", "下限改为七十一秒。",
])
def test_raw_seconds_do_not_supply_a_global_boundary_without_field_and_qualification(source):
    from psychohistory.decision_language import interpret

    assert not any(claim["field"].startswith("duration_") for claim in interpret(source, compose=True)["claims"])


@pytest.mark.parametrize("lead", ["我补充说清楚。", "其他预算已经敲定。", "如果下雨我就带伞。"])
def test_independent_previous_sentence_does_not_cancel_a_direct_duration(lead):
    from psychohistory.decision_language import interpret

    [bound] = [item for item in interpret(lead + "等待时长必须超过七十秒。", compose=True)["claims"]
               if item["field"] == "duration_wait_min"]
    assert bound["value"] == "70" and bound["unit"] == "second"


@pytest.mark.parametrize("source", [
    "等待下限改为七十一。仅限设备空转时。", "等待下限改为七十一。仅作演示。",
    "等待下限改为七十一秒。停机时才适用。", "等待下限改为6000000001秒。",
    "等待下限改为6000000001。", "等待下限改为一万亿分钟。", "等待下限改为七十一米。",
])
def test_native_duration_correction_checks_scope_dimension_and_precision(source):
    hub = ConversationHub()
    preview = hub.start("我想在「青禾」和「墨竹」之间选一个。青禾：等待时长七十一秒。墨竹：等待时长七十三秒。"
                        "等待时长必须超过七十秒。", release=True)
    settled = hub.confirm(preview["session_id"], preview["revision"], accept_context=True,
                          claim_ids=[item["id"] for item in preview["claims"]],
                          option_ids=[item["id"] for item in preview["options"]], session_instance=preview["session_instance"])
    assert [item["status"] for item in settled["analysis"]["feasibility"]] == ["ACCEPT", "ACCEPT"]
    changed = hub.turn(settled["session_id"], settled["revision"], source, session_instance=settled["session_instance"])
    assert not any(item["kind"] == "revision" for item in changed["claims"])


@pytest.mark.parametrize(("horizon", "unit", "measurement_unit", "threshold", "expected"), [
    (None, "分钟", "分钟", "1", "BLOCKED"),
    (None, "min", "minutes", "1", "BLOCKED"),
    (None, "second", "秒钟", "1", "BLOCKED"),
    (None, "分钟", "秒", "2", "UNRESOLVED"),
    ("后续试运行", "分钟", "分钟", "1", "ACCEPT"),
    (None, "分钟", "分钟", "1000000000000", "UNRESOLVED"),
])
def test_structured_elapsed_bound_shares_native_axis_only_with_the_same_scope(horizon, unit, measurement_unit,
                                                                            threshold, expected):
    from copy import deepcopy
    from psychohistory.decision_conversation_api import invoke

    hub = ConversationHub()
    first = hub.start("我想在「青禾」和「墨竹」之间选一个。青禾：等待时长七十一秒。墨竹：等待时长七十三秒。"
                      "等待时长必须超过七十秒。", release=True)
    instance = first["session_instance"]
    checked = hub.confirm(first["session_id"], first["revision"], accept_context=True,
                          claim_ids=[x["id"] for x in first["claims"]], option_ids=[x["id"] for x in first["options"]],
                          session_instance=instance)
    manual = deepcopy(checked["state"])
    manual["constraints"].append({"id": "manual", "label": "等待时间", "unit": unit, "threshold": threshold,
                                  "operator": "<", "source": "高级入口确认上限", "horizon": horizon})
    for item in manual["options"]:
        item["measurements"]["manual"] = {"lower": "0.9", "upper": "0.9", "unit": measurement_unit,
                                           "kind": "fact", "source": "高级入口时长观测", "horizon": horizon}
    combined = invoke(hub, "analyze", {"session_id": checked["session_id"], "revision": checked["revision"],
                                       "session_instance": instance, "state": manual, "confirmed": True}, release=True)
    if expected == "BLOCKED":
        assert combined["analysis"] is None
    else:
        assert [item["status"] for item in combined["analysis"]["feasibility"]] == [expected, expected]
    assert {c["unit"] for c in combined["state"]["constraints"]} == ({"秒", "分钟"} if horizon or
                                                                    threshold == "1000000000000" else {"秒"})


@pytest.mark.parametrize(("field", "facts", "old_value", "correction", "new_value", "verdicts"), [
    ("cost_max", "方案甲费用480元。方案乙费用440元。预算不能超过500元。", "500", "预算上限改为450元。",
     "450", ["REJECT", "ACCEPT"]),
    ("accuracy_min", "方案甲：准确率95%。方案乙：准确率90%。准确率必须不低于90%。", "0.9", "准确率下限改为92%。",
     "0.92", ["ACCEPT", "REJECT"]),
    ("transport_distance_max", "方案甲：运输距离1.1米。方案乙：运输距离1.3米。运输距离不能超过1米。", "1",
     "运输距离上限改为一米二。", "1.2", ["ACCEPT", "REJECT"]),
])
def test_exact_replacement_retires_unconfirmed_constraint_without_confirming_it(
        field, facts, old_value, correction, new_value, verdicts, tmp_path):
    from psychohistory.decision_conversation_api import invoke
    from psychohistory.decision_records import DecisionRecords

    records = DecisionRecords(tmp_path / "decisions")
    hub = ConversationHub(records=records)

    def call(action, view=None, **request):
        if view:
            request.update({key: view[key] for key in ("session_id", "session_instance", "revision")})
        return invoke(hub, action, request, release=True)

    view = call("start", question="我想在「方案甲」和「方案乙」之间选一个。" + facts)
    [old] = [item for item in view["claims"] if item["field"] == field]
    assert old["value"] == old_value and old["status"] == "PROVISIONAL"
    view = call("turn", view, text=old["source"] + "。")
    view = call("turn", view, text=correction)
    [new] = [item for item in view["claims"] if item["kind"] == "revision"]
    assert new["prior_ids"] == [old["id"]] and new["value"] == new_value
    assert view["summary"]["focus"] is None and view["analysis"] is None
    short = call("turn", view, text="对。")
    assert [item["status"] for item in short["claims"] if item["field"] == field] == ["PROVISIONAL", "PROVISIONAL"]
    short = call("turn", short, text=old["source"] + "。")
    assert not short["semantic"]["pending_proposal_replacements"][0]["available"]
    short = call("turn", short, text=correction)
    assert [item["id"] for item in short["claims"] if item["field"] == field] == [old["id"], new["id"]]
    assert short["semantic"]["pending_proposal_replacements"][0]["available"]
    replacement = {"claim_id": new["id"], "supersedes": old["id"]}
    with pytest.raises(ValueError):
        call("confirm", short, corrections=[replacement])
    with pytest.raises(ValueError):
        call("confirm", short, claim_ids=[old["id"]])
    settled = call("confirm", short, accept_context=True, corrections=[{**replacement, "replace_provisional": True}],
                   claim_ids=[item["id"] for item in short["claims"] if item["kind"] == "measurement"],
                   option_ids=[item["id"] for item in short["options"]])
    retired, active = [item for item in settled["claims"] if item["field"] == field]
    assert retired["status"] == "OBSOLETE" and retired["confirmed_at"] is None
    assert active["id"] == new["id"] and active["status"] == "USER_CONFIRMED"
    assert active["replaces_proposal"] == old["id"] and active["supersedes"] is None
    assert active["proposal_replacement_revision"] > active["source_revision"] == new["source_revision"]
    assert [item["status"] for item in settled["analysis"]["feasibility"]] == verdicts
    epoch = records.grant()["epoch"]
    saved = call("save", settled, epoch=epoch, save_confirmed=True)
    [snapshot] = DecisionRecords(records.root).get(epoch, saved["decision_id"])["snapshots"]
    evidence = {item["id"]: item for item in snapshot["analysis"]["conversation"]["evidence_history"]}
    assert evidence[old["id"]]["source"] == old["source"] and evidence[old["id"]]["confirmed_at"] is None
    assert evidence[new["id"]]["replaces_proposal"] == old["id"]
    withdrawn = call("withdraw_evidence", settled, claim_ids=[new["id"]], confirmed=True)
    assert all(item["id"] != f"talk-{field}" for item in withdrawn["state"]["constraints"])
    assert next(item for item in withdrawn["claims"] if item["id"] == old["id"])["status"] == "OBSOLETE"
    with pytest.raises(ValueError):
        call("confirm", withdrawn, claim_ids=[old["id"]])


@pytest.mark.parametrize("later", ["预算上限改为四百元五。", "预算上限还没确定。", "预算不能超过500元。",
                                      "预算上限改为460元。"])
def test_new_unresolved_edit_prevents_an_older_proposal_replacement(later):
    from psychohistory.decision_conversation_api import invoke

    hub = ConversationHub()

    def request(action, view=None, **values):
        if view:
            values.update({key: view[key] for key in ("session_id", "session_instance", "revision")})
        return invoke(hub, action, values, release=True)

    view = request("start", question="预算不能超过500元。")
    view = request("turn", view, text="预算上限改为450元。")
    [review] = view["semantic"]["pending_proposal_replacements"]
    assert review["available"]
    view = request("turn", view, text="经纪人提到，预算上限改为400元。")
    assert view["semantic"]["pending_proposal_replacements"] == [review]
    view = request("turn", view, text=later)
    assert view["semantic"]["pending_proposal_replacements"] == [{**review, "available": False}]
    with pytest.raises(ValueError):
        request("confirm", view, corrections=[{"claim_id": review["replacement_claim_id"],
                "supersedes": review["prior_claim_id"], "replace_provisional": True}])
    dismissed = request("confirm", view, dismiss_claim_ids=[review["replacement_claim_id"]])
    assert "pending_proposal_replacements" not in dismissed["semantic"]
    if later == "预算上限改为460元。":
        [competing] = dismissed["semantic"]["competing_revisions"]
        for claim_id in (competing["claim_id"], review["prior_claim_id"]):
            with pytest.raises(ValueError):
                request("confirm", dismissed, claim_ids=[claim_id])
    else:
        assert [item["status"] for item in dismissed["claims"]] == ["PROVISIONAL", "DISMISSED"]


def test_numeric_proposal_replacement_cannot_discard_an_independent_phase_revision():
    from psychohistory.decision_conversation_api import invoke

    hub = ConversationHub()

    def request(action, view=None, **values):
        if view:
            values.update({key: view[key] for key in ("session_id", "session_instance", "revision")})
        return invoke(hub, action, values, release=True)

    view = request("start", question="准确率必须不低于90%。")
    view = request("turn", view, text="准确率的要求仅用于正式交付，试验阶段不套用这个底线。")
    scope = next(item for item in view["claims"] if item["kind"] == "scope_narrowing")
    view = request("turn", view, text="准确率下限改为92%。")
    [review] = view["semantic"]["pending_proposal_replacements"]
    assert not review["available"]
    with pytest.raises(ValueError):
        request("confirm", view, accept_context=True, corrections=[{"claim_id": review["replacement_claim_id"],
                "supersedes": review["prior_claim_id"], "replace_provisional": True}])
    assert next(item for item in view["claims"] if item["id"] == scope["id"])["status"] == "PROVISIONAL"
    kept = request("confirm", view, dismiss_claim_ids=[review["replacement_claim_id"]])
    assert next(item for item in kept["claims"] if item["id"] == scope["id"])["scope_confirmation_available"]


def test_composes_two_typed_bounds_with_shared_guard_and_exact_unicode_spans():
    text = "🧭。如果下雨，就我的步行时间必须低于二十分钟且等待时间至少五分钟。"
    result = propose(text)
    assert result == propose(text)
    assert result["authority"] == "NONE"
    left, right = result["candidates"]
    assert [item["kind"] for item in (left, right)] == ["upper_strict", "lower_inclusive"]
    assert left["parts"]["metric"]["source"] == "步行时间"
    assert left["parts"]["quantity"]["source"] == "二十分钟"
    assert right["parts"]["operator"]["source"] == "至少"
    assert right["parts"]["conjunction"]["source"] == "且"
    assert "conjunction" not in left["parts"]
    assert left["parts"]["guard"] == right["parts"]["guard"]
    assert left["parts"]["guard"]["source"] == "如果下雨"
    for item in (left, right):
        for anchor in (item, *item["parts"].values()):
            assert text[anchor["span"]["start"]:anchor["span"]["end"]] == anchor["source"]


@pytest.mark.parametrize("text", [
    "等待时间至少五分钟？",
    "他说：「等待时间至少五分钟。」",
    "不是等待时间至少五分钟",
    "等待时间至少五米",
    "如果下雨，等待时间至少五分钟",
    "如果下雨，就等待时间至少五分钟且临时调整安排",
    "等待时间至少五分钟或者步行时间最多十分钟",
    "等待时间最多五到十分钟",
    "供应商说等待时间至少五分钟",
    "方案甲的等待时间原先为五分钟",
])
def test_abstains_on_unresolved_scope_or_type(text):
    assert propose(text)["candidates"] == []


def test_native_ingress_exposes_candidate_without_changing_projection_and_supports_rollback():
    text = "比较方案甲和方案乙。方案甲的等待时间为五分钟。"
    registry = registry_module.compositional_registry()
    key = registry.describe()[0]["key"]
    hub = ConversationHub(candidate_parsers=registry)
    expected = ConversationHub().start(text, release=True)
    actual = hub.start(text, release=True)
    assert [{k: v for k, v in claim.items() if k != "recorded_at"} for claim in actual["claims"]] == [
        {k: v for k, v in claim.items() if k != "recorded_at"} for claim in expected["claims"]
    ]
    assert actual["analysis"] == expected["analysis"]
    [result] = actual["semantic"]["turns"][0]["alternative_parses"]
    [candidate] = result["candidates"]
    assert candidate["kind"] == "measurement"
    assert candidate["parts"]["subject"]["source"] == "方案甲"
    followup = hub.turn(actual["session_id"], actual["revision"], "等待时间不超过十分钟",
                        session_instance=actual["session_instance"])
    second_turn = followup["semantic"]["turns"][-1]
    assert second_turn["raw_turn"]["turn_index"] == 1
    assert second_turn["alternative_parses"][0]["candidates"][0]["kind"] == "upper_inclusive"
    registry.disable(key)
    assert hub.start(text, release=True)["semantic"]["turns"][0]["alternative_parses"] == []
    registry.enable(key)
    assert hub.start(text, release=True)["semantic"]["turns"][0]["alternative_parses"] == [result]


def test_registry_rejects_forged_nested_anchors():
    spec = ParserSpec("fixture", "1.0.0", "Test", ("anchor",))
    registry = ParserRegistry()
    item = dict(source="等待", start=0, end=2, kind="measurement")
    registry.register(spec, lambda _: [{**item, "parts": {"metric": {"source": "伪造", "start": 0, "end": 2}}}])
    registry.enable(spec.key)
    result = registry.propose(RawTurn("等待", "test", 1, 0, 1))[0]
    assert result["status"] == "INVALID_OUTPUT"
    assert result["candidates"] == []


def test_candidate_respects_utf8_input_limit():
    registry = registry_module.compositional_registry()
    [spec] = registry.describe()
    result = propose("🧭" * (spec["maximum_input_bytes"] // 4 + 1))
    assert result["status"] == "INPUT_LIMIT"


@pytest.mark.parametrize(("text", "modal"), [
    ("🧭。能不能记下两块板的厚度？", "能不能"),
    ("可不可以把校准安排改成晚上？", "可不可以"),
    ("我可以不可以比较两个候选价格？", "可以不可以"),
    ("能不能先看两种选择，另外等待必须少于十五分钟。", "能不能"),
])
def test_modal_questions_do_not_create_a_hard_duty_from_the_interrogative(text, modal):
    state = ConversationHub().start(text, release=True)
    turn = state["semantic"]["turns"][-1]
    [frame] = [item for item in turn["frames"] if item.get("inquiry_modal")]
    cue = frame["inquiry_modal"]
    assert text[cue["span"]["start"]:cue["span"]["end"]] == cue["source"] == modal
    assert frame["epistemic"] == "UNKNOWN" and not frame["hard"]
    hard = [item["source"] for item in turn["obligations"] if item["hard"]]
    assert hard == (["另外等待必须少于十五分钟"] if "另外" in text else [])
    assert state["analysis"] is None


@pytest.mark.parametrize("text", [
    "本次预算不能超过六百元。",
    "我要求不能保存此记录。",
    "能不能把每周工时必须低于三十六小时写入计划？",
    "能不能把禁止保存此记录写进规则？",
    "如果现场必须有审核，能不能改成周五？",
])
def test_modal_question_keeps_independent_and_embedded_duty_evidence(text):
    state = ConversationHub().start(text, release=True)
    hard = [item for item in state["semantic"]["turns"][-1]["obligations"] if item["hard"]]
    assert hard and any("不能" in item["source"] or "必须" in item["source"] for item in hard)
    assert state["analysis"] is None


@pytest.mark.parametrize("text", [
    "我没有禁止保存此记录。",
    "我不禁止保存此记录。",
    "制度并没有明确禁止保存此记录。",
])
def test_negated_prohibition_does_not_create_a_duty(text):
    view = ConversationHub().start(text, release=True)
    assert not any(item["hard"] for item in view["semantic"]["turns"][-1]["obligations"])


@pytest.mark.parametrize("pending_correction", [False, True])
def test_modal_question_cannot_redirect_repeated_short_answers_to_an_old_draft(pending_correction):
    hub = ConversationHub()
    view = hub.start("记录青枫批的静置时间为六十分钟。", release=True)

    def turn(text):
        return hub.turn(view["session_id"], view["revision"], text, session_instance=view["session_instance"])

    if pending_correction:
        [claim] = view["claims"]
        view = hub.confirm(view["session_id"], view["revision"], claim_ids=[claim["id"]],
                           session_instance=view["session_instance"])
        view = turn("把青枫批的静置时间改成八十分钟。")
    assert view["summary"]["focus"].startswith("confirm_")
    pending = view["claims"]
    for text in ("能不能只查看眼下的备选方案？", "对。", "嗯。", "对？", "好。", "对 。", "没错。"):
        view = turn(text)
        assert not (view["summary"]["focus"] or "").startswith("confirm_") and view["claims"] == pending


@pytest.mark.parametrize("text", [
    "能不能把预算改成六百元？",
    "能不能每周占用两小时。",
    "能否审核每周占用两小时。",
])
def test_modal_question_about_a_new_value_has_no_confirmable_fact_draft(text):
    hub = ConversationHub()
    view = hub.start(text, release=True)
    assert not view["claims"] and view["analysis"] is None
    readback = hub.turn(view["session_id"], view["revision"], "对。", session_instance=view["session_instance"])
    assert not readback["claims"] and readback["analysis"] is None


@pytest.mark.parametrize(("text", "trigger", "actor", "action", "mode", "polarity"), [
    ("🧭。如果活动时间重叠，我就不联系场地方。", "如果活动时间重叠", "我", "联系", "REFUSE", "when_true"),
    ("想省开支，可只要仍有手续费我就不参加。", "只要仍有手续费", "我", "参加", "REFUSE", "when_true"),
    ("除非确认技术支持到场，否则我不签约。", "除非确认技术支持到场", "我", "签约", "REFUSE", "when_false"),
    ("一旦防护措施缺失，本人就改选备用方案。", "一旦防护措施缺失", "本人", "改选", "SUBSTITUTE", "when_true"),
    ("如果旧航班停运，我就改乘当天列车。", "如果旧航班停运", "我", "改乘", "SUBSTITUTE", "when_true"),
    ("如果交付还要附加费用，就不接受。", "如果交付还要附加费用", None, "接受", "REFUSE", "when_true"),
    ("除非手续费取消，不然我不参加。", "除非手续费取消", "我", "参加", "REFUSE", "when_false"),
    ("如果排期太满，最终我不参加。", "如果排期太满", "我", "参加", "REFUSE", "when_true"),
    ("如果主办方说“我就不参加”，我就改乘地铁。", "如果主办方说“我就不参加”", "我", "改乘", "SUBSTITUTE", "when_true"),
])
def test_conditional_disposition_combines_trigger_author_action_and_polarity(text, trigger, actor, action, mode, polarity):
    view = ConversationHub().start(text, release=True)
    turn = view["semantic"]["turns"][-1]
    [decision] = [frame["conditional_disposition"] for frame in turn["frames"] if "conditional_disposition" in frame]
    assert (decision["mode"], decision["polarity"], decision["authority"]) == (mode, polarity, "NONE")
    for field, expected in (("guard", trigger), ("actor", actor), ("action", action)):
        anchor = decision[field]
        if expected is None:
            assert anchor is None
        else:
            assert text[anchor["span"]["start"]:anchor["span"]["end"]] == anchor["source"] == expected
    assert any(item["hard"] and item["condition"] == trigger for item in turn["obligations"])
    assert view["analysis"] is None


def test_necessary_trigger_is_preserved_separately_from_sufficient_trigger():
    view = ConversationHub().start("只有旧线停运，我才改乘公交。", release=True)
    [decision] = [frame["conditional_disposition"] for frame in view["semantic"]["turns"][-1]["frames"]
                  if "conditional_disposition" in frame]
    assert decision["guard_role"] == "NECESSARY" and decision["authority"] == "NONE"


def test_unless_with_necessary_branch_keeps_the_complement_on_false():
    text = "除非材料齐全，我才改用备用方案，不然我就不参加。"
    view = ConversationHub().start(text, release=True)
    turn = view["semantic"]["turns"][-1]
    decisions = [frame["conditional_disposition"] for frame in turn["frames"]
                 if "conditional_disposition" in frame]
    assert [(item["guard_role"], item["polarity"]) for item in decisions] == [
        ("NECESSARY", "when_true"), ("SUFFICIENT", "when_false"),
    ]
    assert decisions[0]["guard"] == decisions[1]["guard"]
    assert not view["analysis"]


def test_inline_refusal_preserves_hard_scope_for_review_without_inventing_a_trigger_boundary():
    view = ConversationHub().start("如果费用再涨我不参加。", release=True)
    turn = view["semantic"]["turns"][-1]
    assert not any(frame.get("conditional_disposition") for frame in turn["frames"])
    [obligation] = [item for item in turn["obligations"] if item["hard"]]
    assert obligation["source"] == "如果费用再涨我不参加" and obligation["reason"] == "VERIFY_CONDITION"
    assert view["analysis"] is None


@pytest.mark.parametrize("text", [
    "如果下雨，我就不舒服。",
    "同事说，只要费用又涨，我就不参加。",
    "如果需要重新排期，我也许不联系主办方。",
    "如果道路施工，我最好改乘地铁。",
    "只要有空，我就去听公开课。",
    "只要发现空调有异味，我就不参加？",
    "如果下周安排合适，供应商就不参加。",
    "假如当初核对了账单，我就不续租。",
    "如果当时知道实际价格，我就不接受。",
    "「一旦下雨我就不参加」。",
    "'如果下雨我就不参加'。",
    "如果旧航班停运，我就改乘不了当天列车。",
    "如果对方出价够高，我就拒绝不了。",
    "如果下雨，我就不去不行。",
    "只要费用还涨，我就不参加吧。",
    "如果下雨，我就不参加，行吗。",
    "主持人说，如果下雨，我就改乘地铁。",
    "如果下雨，我就改乘地铁，这是同事说的。",
    "如果发现有缺陷，我就不做作地掩饰。",
    "如果旧航班取消，我就改乘地铁或者等消息。",
    "如果下雨，我就不参加，这是个例子。",
    "如果下雨，我就不参加，这只是个举例。",
    "同事说。如果下雨，我就改乘地铁。",
    "如果下雨，我不参加；以上是同事说的。",
    "如果下雨，我就不参加。那只是一个假设。",
])
def test_conditional_disposition_distinguishes_observation_report_question_and_tentative_intent(text):
    view = ConversationHub().start(text, release=True)
    turn = view["semantic"]["turns"][-1]
    assert not any(frame.get("conditional_disposition") for frame in turn["frames"])
    assert not any(item["hard"] for item in turn["obligations"])
    assert view["analysis"] is None


@pytest.mark.parametrize(("text", "marker", "operator", "legacy_operator"), [
    ("门票120元以内才考虑。", "以内", "<=", None),
    ("补贴120元以上才考虑。", "以上", ">=", None),
    ("票价：八十元以下才考虑。", "以下", "<=", None),
    ("费用 六百元 以内 才考虑。", "以内", "<=", "<="),
])
def test_postfix_decision_bound_is_grounded_and_descriptive(text, marker, operator, legacy_operator):
    state = ConversationHub().start(text, release=True)
    [frame] = state["semantic"]["turns"][-1]["frames"]
    bound = frame["qualified_bound"]
    assert bound["operator"] == operator
    assert bound["authority"] == "NONE"
    for key, expected in (("comparison", marker), ("qualification", "才考虑")):
        anchor = bound[key]
        assert text[anchor["span"]["start"]:anchor["span"]["end"]] == anchor["source"] == expected
    assert frame["operator"] == legacy_operator
    assert not state["claims"]
    assert state["analysis"] is None


@pytest.mark.parametrize("text", [
    "门票120元以内才考虑吗？",
    "门票不在120元以内才考虑。",
    "门票120元以内才考虑只是广告文案。",
    "店主说门票120元以内才考虑。",
    "门票120元以内才考虑这条要求作废。",
])
def test_unsupported_postfix_decision_bounds_are_not_promoted(text):
    state = ConversationHub().start(text, release=True)
    frames = state["semantic"]["turns"][-1]["frames"]
    assert not any("qualified_bound" in frame for frame in frames)
    assert not any(claim["kind"] in {"constraint", "strict_constraint"} for claim in state["claims"])


@pytest.mark.parametrize("text", [
    "预算不是500元以内才考虑。",
    "预算并非五百元以内才考虑。",
    "我没说预算500元以内才考虑。",
])
def test_negated_bare_budget_does_not_generate_upper_bound(text):
    state = ConversationHub().start(text, release=True)
    assert not any(claim["field"] == "cost_max" for claim in state["claims"])
    assert state["analysis"] is None


def test_bare_budget_and_explicit_correction_keep_upper_bound():
    hub = ConversationHub()
    state = hub.start("预算500元。", release=True)
    [budget] = [claim for claim in state["claims"] if claim["field"] == "cost_max"]
    assert budget["value"] == "500" and budget["operator"] == "<="
    state = hub.confirm(state["session_id"], state["revision"], claim_ids=[budget["id"]],
                        session_instance=state["session_instance"])
    state = hub.turn(state["session_id"], state["revision"], "预算上限改为450元。",
                     session_instance=state["session_instance"])
    [edit] = [claim for claim in state["claims"] if claim["kind"] == "revision"]
    assert edit["value"] == "450" and edit["prior_ids"] == [budget["id"]]


def _confirmed_budget_edit_fixture():
    hub = ConversationHub()
    view = hub.start("小林说预算500元以内，或者提供接送，但我要求预算600元以内。", release=True)
    [budget] = [item for item in view["claims"] if item["field"] == "cost_max"]
    view = hub.confirm(view["session_id"], view["revision"], claim_ids=[budget["id"]],
                       session_instance=view["session_instance"])
    return hub, view, budget["id"]


@pytest.mark.parametrize(("text", "reason"), [
    ("500元的预算上限改为450元。", "VERIFY_REVISION"),
    ("预算上限从500元改为450元。", "VERIFY_REVISION"),
    ("预算上限从800元改为450元。", "VERIFY_REVISION"),
    ("预算上限从600美元改为450元。", "VERIFY_REVISION"),
    ("预算上限从美元600改为450元。", "VERIFY_REVISION"),
    ("取消500元的预算上限。", "VERIFY_REVISION"),
    ("小林说预算上限改为450元。", "VERIFY_SUBJECT"),
    ("小林转述600元的预算上限改为450元。", "VERIFY_SUBJECT"),
])
def test_budget_edit_with_mismatched_or_reported_target_does_not_expose_a_claim(text, reason):
    hub, view, budget = _confirmed_budget_edit_fixture()
    view = hub.turn(view["session_id"], view["revision"], text, session_instance=view["session_instance"])
    assert [(item["id"], item["status"]) for item in view["claims"]] == [(budget, "USER_CONFIRMED")]
    turn = view["semantic"]["turns"][-1]
    [edit] = turn["edits"]
    assert not edit.get("prior_ids") and not edit.get("prior_claim_ids")
    assert any(item["source"] == text[:-1] and item["reason"] == reason for item in turn["obligations"])


@pytest.mark.parametrize("text", ["预算上限从600元改为450元。", "600元的预算上限改为450元。",
                                  "预算上限从人民币600改为450元。"])
def test_budget_edit_binds_exact_active_old_value(text):
    from types import SimpleNamespace

    hub, view, budget = _confirmed_budget_edit_fixture()
    view = hub.turn(view["session_id"], view["revision"], text, session_instance=view["session_instance"])
    [revision] = [item for item in view["claims"] if item["kind"] == "revision"]
    assert revision["value"] == "450"
    assert revision["metadata"]["revision_binding"]["prior_claim_id"] == budget
    confirmed = hub.confirm(view["session_id"], view["revision"],
                            corrections=[SimpleNamespace(claim_id=revision["id"], supersedes=budget)],
                            session_instance=view["session_instance"])
    states = {item["id"]: item["status"] for item in confirmed["claims"]}
    assert states == {budget: "SUPERSEDED", revision["id"]: "USER_CONFIRMED"}


def test_exact_old_value_withdrawal_withdraws_the_budget_without_adding_a_claim():
    hub, view, budget = _confirmed_budget_edit_fixture()
    view = hub.turn(view["session_id"], view["revision"], "取消600元的预算上限。", session_instance=view["session_instance"])
    [edit] = view["semantic"]["turns"][-1]["edits"]
    assert edit["requires"] == "withdraw_evidence" and edit["prior_claim_ids"] == [budget]
    withdrawn = hub.turn(view["session_id"], view["revision"], "对。", session_instance=view["session_instance"])
    assert [(item["id"], item["status"]) for item in withdrawn["claims"]] == [(budget, "WITHDRAWN")]


def test_budget_edit_without_active_old_value_remains_unresolved():
    hub = ConversationHub()
    view = hub.start("小林说预算500元以内，或者提供接送。", release=True)
    view = hub.turn(view["session_id"], view["revision"], "预算上限从500元改为450元。",
                    session_instance=view["session_instance"])
    assert not view["claims"]
    [edit] = view["semantic"]["turns"][-1]["edits"]
    assert edit["status"] == "UNRESOLVED_TARGET" and edit["needs_target"]


def test_old_value_budget_edit_keeps_condition_without_binding_the_current_limit():
    hub, view, budget = _confirmed_budget_edit_fixture()
    view = hub.turn(view["session_id"], view["revision"], "如果能退款，预算上限从600元改为450元。",
                    session_instance=view["session_instance"])
    turn = view["semantic"]["turns"][-1]
    [obligation] = [item for item in turn["obligations"] if item["source"] == "预算上限从600元改为450元"]
    assert obligation["condition"] == "如果能退款" and obligation["reason"] == "VERIFY_CONDITION"
    [edit] = turn["edits"]
    assert not edit.get("prior_ids") and not edit.get("prior_claim_ids")
    assert next(item for item in view["claims"] if item["id"] == budget)["status"] == "USER_CONFIRMED"


@pytest.mark.parametrize("text", [
    "之前预算是500元，这次预算上限改为450元。",
    "预算上限原来是500元，改为450元。",
    "之前预算是500元，之前预算是600元，这次预算上限改为450元。",
    "之前预算是美元600，这次预算上限改为450元。",
    "试验阶段预算原来是600元，预算上限改为450元。",
])
def test_adjacent_old_budget_edit_needs_matching_unambiguous_scope(text):
    hub, view, budget = _confirmed_budget_edit_fixture()
    view = hub.turn(view["session_id"], view["revision"], text, session_instance=view["session_instance"])
    assert not any(item["kind"] == "revision" for item in view["claims"])
    assert next(item for item in view["claims"] if item["id"] == budget)["status"] == "USER_CONFIRMED"
    turn = view["semantic"]["turns"][-1]
    [edit] = turn["edits"]
    assert edit["status"] == "UNRESOLVED_TARGET" and not edit.get("prior_ids")
    assert any(item["source"] == edit["target"]["source"] and item["reason"] == "VERIFY_REVISION"
               for item in turn["obligations"])


@pytest.mark.parametrize("text", [
    "之前预算是六百块钱，这次预算上限改为450元。",
    "预算上限原来是600元，改为450元。",
])
def test_adjacent_explicit_old_budget_binds_original_confirmed_record(text):
    from types import SimpleNamespace

    hub, view, budget = _confirmed_budget_edit_fixture()
    view = hub.turn(view["session_id"], view["revision"], text, session_instance=view["session_instance"])
    [draft] = [item for item in view["claims"] if item["kind"] == "revision"]
    assert draft["value"] == "450" and draft["metadata"]["revision_binding"]["prior_claim_id"] == budget
    [edit] = view["semantic"]["turns"][-1]["edits"]
    assert edit["prior_claim_ids"] == [budget] and edit["requires"] == "confirm_correction"
    view = hub.confirm(view["session_id"], view["revision"],
                       corrections=[SimpleNamespace(claim_id=draft["id"], supersedes=budget)],
                       session_instance=view["session_instance"])
    assert next(item for item in view["claims"] if item["id"] == budget)["status"] == "SUPERSEDED"
    assert next(item for item in view["claims"] if item["id"] == draft["id"])["supersedes"] == budget


@pytest.mark.parametrize("suffix", ["这是小林说的", "这只是小林的建议"])
def test_postposed_budget_attribution_does_not_expose_a_revision(suffix):
    hub, view, budget = _confirmed_budget_edit_fixture()
    text = f"🧭。预算上限改为450元，{suffix}。"
    view = hub.turn(view["session_id"], view["revision"], text, session_instance=view["session_instance"])
    assert [(item["id"], item["status"]) for item in view["claims"]] == [(budget, "USER_CONFIRMED")]
    turn = view["semantic"]["turns"][-1]
    [relation] = [item for item in turn["relations"] if item["kind"] == "attribution" and
                  item["target"]["source"] == "预算上限改为450元"]
    assert relation["actor"]["source"] == "小林" and relation["authority"] == "NONE"
    for anchor in (relation["actor"], relation["target"]):
        assert text[anchor["span"]["start"]:anchor["span"]["end"]] == anchor["source"]


@pytest.mark.parametrize("text", [
    "之前预算是500元。这次预算上限改为450元。",
    "之前预算是500元。预算上限改为450元。",
    "之前预算是500元。之前预算是600元。这次预算上限改为450元。",
    "之前预算是600美元。这次预算上限改为450元。",
    "试验阶段预算原来是600元。这次预算上限改为450元。",
])
def test_cross_sentence_old_budget_edit_withholds_unresolved_old_record(text):
    hub, view, budget = _confirmed_budget_edit_fixture()
    view = hub.turn(view["session_id"], view["revision"], text, session_instance=view["session_instance"])
    assert not any(item["kind"] == "revision" for item in view["claims"])
    assert next(item for item in view["claims"] if item["id"] == budget)["status"] == "USER_CONFIRMED"
    [edit] = view["semantic"]["turns"][-1]["edits"]
    assert edit["status"] == "UNRESOLVED_TARGET" and not edit.get("prior_ids")


@pytest.mark.parametrize("text", [
    "之前预算是600元。这次预算上限改为450元。",
    "预算上限原来是600元。改为450元。",
])
def test_cross_sentence_exact_old_budget_edit_retains_confirmable_binding(text):
    from types import SimpleNamespace

    hub, view, budget = _confirmed_budget_edit_fixture()
    view = hub.turn(view["session_id"], view["revision"], text, session_instance=view["session_instance"])
    [draft] = [item for item in view["claims"] if item["kind"] == "revision"]
    assert draft["value"] == "450" and draft["metadata"]["revision_binding"]["prior_claim_id"] == budget
    view = hub.confirm(view["session_id"], view["revision"],
                       corrections=[SimpleNamespace(claim_id=draft["id"], supersedes=budget)],
                       session_instance=view["session_instance"])
    assert next(item for item in view["claims"] if item["id"] == draft["id"])["supersedes"] == budget


@pytest.mark.parametrize(("boundary", "report"), [
    ("。", "这是小林说的"),
    ("；", "这只是小林的建议"),
    ("\n", "这是小林说的，合同还没签"),
    ("。", "这条预算更正是小林转述的"),
    ("。", "这个改动来自小林的转述"),
])
def test_cross_sentence_budget_attribution_is_an_exact_non_mutating_reference(boundary, report):
    hub, view, budget = _confirmed_budget_edit_fixture()
    text = f"🧭。预算上限改为450元{boundary}{report}。"
    view = hub.turn(view["session_id"], view["revision"], text, session_instance=view["session_instance"])
    assert [(item["id"], item["status"]) for item in view["claims"]] == [(budget, "USER_CONFIRMED")]
    turn = view["semantic"]["turns"][-1]
    [edit] = turn["edits"]
    assert edit["target"]["source"] == "预算上限改为450元" and not edit.get("prior_claim_ids")
    [relation] = [item for item in turn["relations"] if item["kind"] == "attribution" and
                  item["target"]["source"] == edit["target"]["source"]]
    assert relation["actor"]["source"] == "小林" and relation["authority"] == "NONE"
    for anchor in (relation["actor"], relation["target"]):
        assert text[anchor["span"]["start"]:anchor["span"]["end"]] == anchor["source"]


def test_cross_sentence_reported_withdrawal_cannot_withdraw_the_budget():
    hub, view, budget = _confirmed_budget_edit_fixture()
    view = hub.turn(view["session_id"], view["revision"], "取消预算上限。这是小林说的。",
                    session_instance=view["session_instance"])
    [edit] = view["semantic"]["turns"][-1]["edits"]
    assert not edit.get("requires") and not edit.get("prior_claim_ids")
    view = hub.turn(view["session_id"], view["revision"], "对。", session_instance=view["session_instance"])
    assert [(item["id"], item["status"]) for item in view["claims"]] == [(budget, "USER_CONFIRMED")]


def _budget_turn(hub, view, text):
    return hub.turn(view["session_id"], view["revision"], text, session_instance=view["session_instance"])


@pytest.mark.parametrize("report", [
    "这是小林说的。",
    "  这条预算更正是小林转述的。 ",
    "这只是小林的建议。",
    "这个改动来自小林的转述。",
])
def test_later_budget_attribution_retires_only_the_identified_pending_correction(report):
    from types import SimpleNamespace

    hub, view, budget = _confirmed_budget_edit_fixture()
    proposed = _budget_turn(hub, view, "预算上限改为450元。")
    original_turn = proposed["semantic"]["turns"][-1]
    [draft] = [item for item in proposed["claims"] if item["kind"] == "revision"]
    checked = _budget_turn(hub, proposed, report)
    assert [(item["id"], item["status"]) for item in checked["claims"]] == [
        (budget, "USER_CONFIRMED"), (draft["id"], "DISMISSED"),
    ]
    assert checked["semantic"]["turns"][-2] == original_turn
    turn = checked["semantic"]["turns"][-1]
    relation = turn["budget_edit_attribution"]
    assert not turn["edits"] and relation["authority"] == "NONE"
    assert relation["target_revision"] == proposed["revision"]
    assert relation["target"] == original_turn["edits"][0]["target"]
    assert relation["evidence_id"] == budget and relation["draft_id"] == draft["id"]
    actor = relation["actor"]
    assert report[actor["span"]["start"]:actor["span"]["end"]] == actor["source"] == "小林"
    assert [item["source"] for item in checked["semantic"]["blocking_obligations"]] == [
        "小林说预算500元以内，或者提供接送",
    ]
    with pytest.raises(ValueError, match="仅可确认待核对"):
        hub.confirm(checked["session_id"], checked["revision"],
                    corrections=[SimpleNamespace(claim_id=draft["id"], supersedes=budget)],
                    session_instance=checked["session_instance"])


@pytest.mark.parametrize("report", ["这是小林说的。", "这只是小林的建议。", "这个改动来自小林的转述。"])
def test_later_budget_attribution_releases_withdrawal_challenge_and_preserves_explicit_authority(report):
    hub, view, budget = _confirmed_budget_edit_fixture()
    proposed = _budget_turn(hub, view, "取消预算上限。")
    assert proposed["summary"]["focus"] == f"confirm_withdrawal:{budget}"
    checked = _budget_turn(hub, proposed, report)
    assert checked["summary"]["focus"] != f"confirm_withdrawal:{budget}"
    assert checked["semantic"]["turns"][-1]["budget_edit_attribution"]["evidence_id"] == budget
    checked = _budget_turn(hub, checked, "对。")
    assert [(item["id"], item["status"]) for item in checked["claims"]] == [(budget, "USER_CONFIRMED")]
    withdrawn = hub.withdraw_evidence(checked["session_id"], checked["revision"], [budget],
                                      confirmed=True, session_instance=checked["session_instance"])
    assert [(item["id"], item["status"]) for item in withdrawn["claims"]] == [(budget, "WITHDRAWN")]


def test_later_budget_attribution_preserves_earlier_challenge_and_obsolete_draft():
    hub, view, budget = _confirmed_budget_edit_fixture()
    view = _budget_turn(hub, view, "预算上限改为480元。")
    view = _budget_turn(hub, view, "预算上限改为450元。")
    checked = _budget_turn(hub, view, "这是小林说的。")
    assert [(item["value"], item["status"]) for item in checked["claims"]] == [
        ("600", "UNKNOWN"), ("480", "OBSOLETE"), ("450", "DISMISSED"),
    ]
    assert {item["source"] for item in checked["semantic"]["blocking_obligations"]} >= {"预算上限改为480元"}
    assert "预算上限改为450元" not in {
        item["source"] for item in checked["semantic"]["blocking_obligations"]
    }


@pytest.mark.parametrize("report", [
    "小林说要签合同。", "这是我说的。", "“这是小林说的。”是例句。", "这是小林记录的。", "这是小林没说的。",
])
def test_independent_later_turn_preserves_pending_budget_correction(report):
    hub, view, budget = _confirmed_budget_edit_fixture()
    view = _budget_turn(hub, view, "预算上限改为450元。")
    checked = _budget_turn(hub, view, report)
    assert "budget_edit_attribution" not in checked["semantic"]["turns"][-1]
    [draft] = [item for item in checked["claims"] if item["kind"] == "revision"]
    assert draft["status"] == "PROVISIONAL" and draft["prior_ids"] == [budget]


def test_later_report_after_mixed_edit_turn_does_not_guess_a_target():
    hub, view, budget = _confirmed_budget_edit_fixture()
    view = _budget_turn(hub, view, "预算上限改为450元。合同要签字。")
    checked = _budget_turn(hub, view, "这是小林说的。")
    assert "budget_edit_attribution" not in checked["semantic"]["turns"][-1]
    [draft] = [item for item in checked["claims"] if item["kind"] == "revision"]
    assert draft["status"] == "PROVISIONAL" and draft["prior_ids"] == [budget]


def test_later_named_report_preserves_a_completed_budget_correction():
    from types import SimpleNamespace

    hub, view, budget = _confirmed_budget_edit_fixture()
    proposed = _budget_turn(hub, view, "预算上限改为450元。")
    [draft] = [item for item in proposed["claims"] if item["kind"] == "revision"]
    confirmed = hub.confirm(proposed["session_id"], proposed["revision"],
                            corrections=[SimpleNamespace(claim_id=draft["id"], supersedes=budget)],
                            session_instance=proposed["session_instance"])
    checked = _budget_turn(hub, confirmed, "这条预算更正是小林转述的。")
    assert checked["claims"] == confirmed["claims"]
    assert not checked["semantic"]["turns"][-1]["edits"]
    assert "budget_edit_attribution" not in checked["semantic"]["turns"][-1]


def test_fresh_budget_correction_can_repeat_text_after_attributed_draft_is_retired():
    from types import SimpleNamespace

    hub, view, budget = _confirmed_budget_edit_fixture()
    edit = "预算上限改为450元。"
    view = _budget_turn(hub, view, edit)
    view = _budget_turn(hub, view, "这是小林说的。")
    view = _budget_turn(hub, view, edit)
    retired, fresh = [item for item in view["claims"] if item["kind"] == "revision"]
    assert retired["status"] == "DISMISSED" and fresh["status"] == "PROVISIONAL"
    assert retired["id"] != fresh["id"] and retired["source_revision"] < fresh["source_revision"]
    result = hub.confirm(view["session_id"], view["revision"],
                         corrections=[SimpleNamespace(claim_id=fresh["id"], supersedes=budget)],
                         session_instance=view["session_instance"])
    assert [(item["value"], item["status"]) for item in result["claims"]] == [
        ("600", "SUPERSEDED"), ("450", "DISMISSED"), ("450", "USER_CONFIRMED"),
    ]


@pytest.mark.parametrize(("source", "intervening", "report", "retained"), [
    ("预算上限改为450元。合同要签字。", "", "这条预算更正是小林转述的。", ""),
    ("合同要签字。预算上限改为450元。", "", "那条450元的预算更正是小林说的。", ""),
    ("预算上限改为450元。", "合同要签字。", "  450元那条预算更正是小林转述的。 ", ""),
    ("预算上限改为450元。步行时间要少于30分钟。", "", "这条预算更正是小林转述的。", "步行时间要少于30分钟"),
    ("预算上限改为450元。预算还没确定。", "", "这条预算更正是小林转述的。", "预算还没确定"),
    ("预算上限原来是600元。改为450元。", "", "这条预算更正是小林转述的。", "预算上限原来是600元"),
])
def test_named_attribution_removes_only_the_grounded_budget_edit_span(source, intervening, report, retained):
    hub, view, original = _confirmed_budget_edit_fixture()
    proposed = _budget_turn(hub, view, source)
    [edit] = proposed["semantic"]["turns"][-1]["edits"]
    [draft] = [claim for claim in proposed["claims"] if claim["kind"] == "revision"]
    before = _budget_turn(hub, proposed, intervening) if intervening else proposed
    after = _budget_turn(hub, before, report)
    turn = after["semantic"]["turns"][-1]
    receipt = turn["budget_edit_attribution"]
    assert receipt["target_revision"] == proposed["revision"] and receipt["target"] == edit["target"]
    assert receipt["draft_id"] == draft["id"] and receipt["authority"] == "NONE"
    actor = receipt["actor"]
    assert report[actor["span"]["start"]:actor["span"]["end"]] == actor["source"] == "小林"
    status = {claim["id"]: claim["status"] for claim in after["claims"]}
    assert status[original] == "USER_CONFIRMED" and status[draft["id"]] == "DISMISSED"
    blockers = {obligation["source"] for obligation in after["semantic"]["blocking_obligations"]}
    assert not turn["edits"] and edit["target"]["source"] not in blockers
    assert not retained or retained in blockers


@pytest.mark.parametrize(("older", "newer", "report", "dismissed"), [
    ("450", "480", "这条预算更正是小林转述的。", False),
    ("450", "480", "480元那条预算更正是小林转述的。", True),
    ("450", "480", "450元那条预算更正是小林转述的。", False),
    ("450", "450", "450元那条预算更正是小林转述的。", False),
])
def test_named_attribution_checks_older_budget_sources_before_using_the_active_draft(older, newer, report, dismissed):
    hub, view, original = _confirmed_budget_edit_fixture()
    view = _budget_turn(hub, view, f"预算上限改为{older}元。")
    view = _budget_turn(hub, view, f"预算上限改为{newer}元。")
    checked = _budget_turn(hub, view, report)
    assert [(item["value"], item["status"]) for item in checked["claims"]] == [
        ("600", "UNKNOWN"), (older, "OBSOLETE"), (newer, "DISMISSED" if dismissed else "PROVISIONAL"),
    ]
    assert ("budget_edit_attribution" in checked["semantic"]["turns"][-1]) is dismissed
    assert any(item["source"] == f"预算上限改为{older}元。"[:-1]
               for item in checked["semantic"]["blocking_obligations"])


@pytest.mark.parametrize(("steps", "report"), [
    (("预算上限改为450元。合同要签字。",), "这条预算更正是我说的。"),
    (("预算上限改为450元。", "合同预算是多少？"), "那条预算更正是小林说的。"),
    (("预算上限改为450元。预算上限改为480元。", "预算上限改为450元。"),
     "450元那条预算更正是小林转述的。"),
])
def test_unbound_named_attribution_adds_no_edit_and_preserves_current_eligibility(steps, report):
    hub, view, original = _confirmed_budget_edit_fixture()
    for text in steps:
        view = _budget_turn(hub, view, text)
    checked = _budget_turn(hub, view, report)
    turn = checked["semantic"]["turns"][-1]
    assert "budget_edit_attribution" not in turn and not turn["edits"]
    [draft] = [item for item in checked["claims"] if item["kind"] == "revision"]
    assert draft["status"] == "PROVISIONAL" and draft["prior_ids"] == [original]


@pytest.mark.parametrize("intervening", ["", "合同要签字。"])
def test_named_withdrawal_attribution_requires_current_withdrawal_focus(intervening):
    hub, view, original = _confirmed_budget_edit_fixture()
    view = _budget_turn(hub, view, "取消预算上限。合同要签字。")
    assert view["summary"]["focus"] == f"confirm_withdrawal:{original}"
    if intervening:
        view = _budget_turn(hub, view, intervening)
    checked = _budget_turn(hub, view, "这条预算撤回是小林转述的。")
    turn = checked["semantic"]["turns"][-1]
    assert not turn["edits"] and ("budget_edit_attribution" in turn) is (not intervening)
    checked = _budget_turn(hub, checked, "对。")
    assert [(claim["id"], claim["status"]) for claim in checked["claims"]] == [
        (original, "UNKNOWN" if intervening else "USER_CONFIRMED"),
    ]


@pytest.mark.parametrize(("report", "separator", "fresh"), [
    ("这条预算更正是小林转述的", "。", "预算上限改为480元"),
    ("450元那条预算更正是小林转述的", "；", "预算上限改为480元"),
    ("这是小林说的", "\n", "预算上限改为480元"),
    ("这条预算更正是小林转述的", "。", "600元的预算上限改为480元"),
])
def test_mixed_report_retires_old_draft_and_keeps_new_budget_confirmation(report, separator, fresh):
    from hashlib import sha256
    from types import SimpleNamespace

    from psychohistory.decision_semantics import source_anchor

    hub, view, original = _confirmed_budget_edit_fixture()
    proposed = _budget_turn(hub, view, "预算上限改为450元。")
    [old] = [item for item in proposed["claims"] if item["kind"] == "revision"]
    text = f"  {report}{separator}{fresh}。"
    checked = _budget_turn(hub, proposed, text)
    turn = checked["semantic"]["turns"][-1]
    attribution = turn["budget_edit_attribution"]
    assert attribution["draft_id"] == old["id"] and attribution["target_revision"] == proposed["revision"]
    digest = sha256(text.encode()).hexdigest()
    assert turn["raw_sha256"] == turn["raw_turn"]["raw_sha256"] == digest
    assert attribution["report"] == source_anchor(report, text.index(report), digest)
    assert attribution["actor"] == source_anchor("小林", text.index("小林"), digest)
    [new] = [item for item in checked["claims"] if item["source"] == fresh and item["kind"] == "revision"]
    [edit] = turn["edits"]
    assert edit["target"] == source_anchor(fresh, text.index(fresh), digest)
    assert new["source_revision"] == checked["revision"] and new["prior_ids"] == [original]
    assert [(item["value"], item["status"]) for item in checked["claims"]] == [
        ("600", "UNKNOWN"), ("450", "DISMISSED"), ("480", "PROVISIONAL"),
    ]
    instance = {"session_instance": checked["session_instance"]}
    with pytest.raises(ValueError, match="仅可确认待核对"):
        hub.confirm(checked["session_id"], checked["revision"], **instance,
                    corrections=[SimpleNamespace(claim_id=old["id"], supersedes=original)])
    committed = hub.confirm(checked["session_id"], checked["revision"], **instance,
                            corrections=[SimpleNamespace(claim_id=new["id"], supersedes=original)])
    assert [(item["value"], item["status"]) for item in committed["claims"]] == [
        ("600", "SUPERSEDED"), ("450", "DISMISSED"), ("480", "USER_CONFIRMED"),
    ]


@pytest.mark.parametrize(("text", "retained"), [
    ("🧭。步行时间要少于30分钟。450元那条预算更正是小林转述的。", "步行时间要少于30分钟"),
    ("这条预算更正是小林转述的。预算还没确定。", "预算还没确定"),
])
def test_mixed_attribution_keeps_unrelated_hard_obligations(text, retained):
    hub, view, original = _confirmed_budget_edit_fixture()
    proposed = _budget_turn(hub, view, "预算上限改为450元。")
    checked = _budget_turn(hub, proposed, text)
    turn = checked["semantic"]["turns"][-1]
    assert turn["budget_edit_attribution"]["evidence_id"] == original and not turn["edits"]
    [prior, draft] = checked["claims"]
    assert (prior["status"], draft["status"]) == ("USER_CONFIRMED", "DISMISSED")
    obligation = next(item for item in checked["semantic"]["blocking_obligations"] if item["source"] == retained)
    span = obligation["span"]
    assert text[span["start"]:span["end"]] == retained


def test_mixed_attribution_keeps_a_conditional_new_budget_out_of_correction_authority():
    hub, view, original = _confirmed_budget_edit_fixture()
    view = _budget_turn(hub, view, "预算上限改为450元。")
    view = _budget_turn(hub, view, "这条预算更正是小林转述的。如果能退款，预算上限改为480元。")
    assert view["semantic"]["turns"][-1]["budget_edit_attribution"]["evidence_id"] == original
    assert any(item["source"] == "预算上限改为480元" and item["reason"] == "VERIFY_CONDITION"
               for item in view["semantic"]["blocking_obligations"])
    assert [(item["value"], item["status"]) for item in view["claims"] if item["kind"] == "revision"] == [
        ("450", "DISMISSED"),
    ]


@pytest.mark.parametrize("text", [
    "这是小林说的？步行时间要少于30分钟。",
    "如果能退款；这条预算更正是小林转述的。步行时间要少于30分钟。",
    "这条预算更正是小林转述的。前提是能退款。",
    "「示例。这条预算更正是小林转述的。仅供讨论。」。步行时间要少于30分钟。",
    "旁注（例如。这条预算更正是小林转述的。仅供讨论）。步行时间要少于30分钟。",
    "小周说；这条预算更正是小林转述的。步行时间要少于30分钟。",
    "预算上限改为480元。这条预算更正是小林转述的。",
    "步行时间要少于30分钟。这是小林说的。",
    "这条预算更正是小林转述的。450元那条预算更正是小林转述的。步行时间要少于30分钟。",
])
def test_context_boundaries_prevent_mixed_report_from_reaching_the_old_budget(text):
    hub, view, _ = _confirmed_budget_edit_fixture()
    view = _budget_turn(hub, view, "预算上限改为450元。")
    checked = _budget_turn(hub, view, text)
    assert "budget_edit_attribution" not in checked["semantic"]["turns"][-1]


def test_first_person_mixed_report_preserves_old_correction_eligibility():
    hub, view, original = _confirmed_budget_edit_fixture()
    view = _budget_turn(hub, view, "预算上限改为450元。")
    checked = _budget_turn(hub, view, "这条预算更正是我说的。步行时间要少于30分钟。")
    turn = checked["semantic"]["turns"][-1]
    assert "budget_edit_attribution" not in turn and not turn["edits"]
    [draft] = [item for item in checked["claims"] if item["kind"] == "revision"]
    assert draft["status"] == "PROVISIONAL" and draft["prior_ids"] == [original]


def test_mixed_reported_withdrawal_restores_the_original_budget():
    hub, view, original = _confirmed_budget_edit_fixture()
    proposed = _budget_turn(hub, view, "取消预算上限。")
    checked = _budget_turn(hub, proposed, "这条预算撤回是小林转述的。步行时间要少于30分钟。")
    attribution = checked["semantic"]["turns"][-1]["budget_edit_attribution"]
    assert attribution["evidence_id"] == original and attribution["operation"] == "withdraw_evidence"
    checked = _budget_turn(hub, checked, "对。")
    assert [(item["id"], item["status"]) for item in checked["claims"]] == [(original, "USER_CONFIRMED")]
    assert any(item["source"] == "步行时间要少于30分钟" for item in checked["semantic"]["blocking_obligations"])


@pytest.mark.parametrize("text", [
    "预算500元以内或者提供接送才考虑。",
    "预算500元以内，或者提供接送才考虑。",
    "预算500元以内或预算700元以内才考虑。",
    "本月预算500元以内，或者下月提供接送才考虑。",
    "本月预算500元以内，或者下月预算800元以内才考虑。",
    "每月预算500元以内，或者每周补贴100元才考虑。",
    "预算500元以内，或者提供接送。",
    "预算500元以内，或者预算800元以内。",
    "本月预算500元以内，或下月提供接送。",
])
def test_disjunctive_budget_stays_in_one_unresolved_scope(text):
    state = ConversationHub().start(text, release=True)
    assert not any(claim["field"] in {"cost", "cost_max"} for claim in state["claims"])
    assert all(option["label"] not in text for option in state["options"])
    [item] = state["semantic"]["turns"][-1]["obligations"]
    assert item["source"] == text[:-1] and item["reason"] == "VERIFY_EXPRESSION"
    assert state["analysis"] is None


def test_nested_guard_retains_outer_endpoint_without_authority():
    text = "如果下雨，若车站开放，步行最多十五分钟。"
    view = ConversationHub().start(text, release=True)
    semantic = view["semantic"]["turns"][-1]
    [context] = semantic["nested_guard_candidates"]
    assert context["authority"] == "NONE"
    for name, expected in (("outer", "如果下雨"), ("inner", "若车站开放")):
        anchor = context[name]
        span = anchor["span"]
        assert text[span["start"]:span["end"]] == anchor["source"] == expected
    [active] = [item for item in semantic["relations"] if item["kind"] == "condition"]
    assert active["guard"] == context["inner"]
    assert not view["claims"] and view["analysis"] is None


@pytest.mark.parametrize("text", [
    "如果下雨。若车站开放，步行最多十五分钟。",
    "如果下雨，若走侧门或乘车，步行最多十五分钟。",
    "店主说如果下雨，若车站开放，步行最多十五分钟。",
    "如果下雨，若车站开放，步行最多十五分钟？",
    "如果下雨，若车站开放，步行最多十五分钟只是样稿。",
])
def test_nested_guard_candidate_has_bounded_scope(text):
    view = ConversationHub().start(text, release=True)
    assert not view["semantic"]["turns"][-1].get("nested_guard_candidates")


@pytest.mark.parametrize(("text", "destination"), [
    ("必须离诊所步行十分钟以内。", "诊所"),
    ("看中东边和西边两套房。任何一套都必须离车站步行十五分钟以内。", "车站"),
])
def test_destination_bound_frame_keeps_route_identity(text, destination):
    view = ConversationHub().start(text, release=True)
    [route] = [frame["destination_bound"] for frame in view["semantic"]["turns"][-1]["frames"]
               if "destination_bound" in frame]
    assert route["authority"] == "NONE" and route["operator"] == "<="
    assert route["duration"]["lower"] == ("15" if destination == "车站" else "10")
    assert route["duration"]["unit"] == "minute"
    assert (route.get("scope") or {}).get("source") == ("任何一套都" if destination == "车站" else None)
    anchor = route["destination"]
    assert text[anchor["span"]["start"]:anchor["span"]["end"]] == anchor["source"] == destination
    assert not any(claim["kind"] in {"constraint", "strict_constraint"} for claim in view["claims"])
    assert view["analysis"] is None


@pytest.mark.parametrize("text", [
    "房东说必须离车站步行十五分钟以内。",
    "如果下雨，必须离车站步行十五分钟以内。",
    "必须离车站步行十五分钟以内吗？",
    "必须离车站或诊所步行十五分钟以内。",
])
def test_uncertain_route_does_not_gain_descriptive_destination_bound(text):
    view = ConversationHub().start(text, release=True)
    assert not any("destination_bound" in frame for frame in view["semantic"]["turns"][-1]["frames"])


def test_destination_correction_matches_one_explicit_destination_descriptively():
    hub = ConversationHub()
    view = hub.start("必须离车站步行十五分钟以内。必须离诊所步行十分钟以内。", release=True)
    prior = view["semantic"]["turns"][-1]["frames"][0]

    def turn(state, text):
        return hub.turn(state["session_id"], state["revision"], text, session_instance=state["session_instance"])

    missing = turn(view, "学校的步行上限改为十二分钟。")
    assert not missing["semantic"]["turns"][-1].get("destination_edit_candidates")
    matched = turn(missing, "车站的步行上限改为十二分钟。")
    [edit] = matched["semantic"]["turns"][-1]["destination_edit_candidates"]
    assert edit["prior_frame_id"] == prior["id"]
    assert edit["destination"]["source"] == "车站"
    assert edit["duration"]["lower"] == "12" and edit["authority"] == "NONE"
    assert not matched["claims"] and matched["analysis"] is None


def test_destination_correction_requires_matching_explicit_time_scope():
    hub = ConversationHub()
    view = hub.start("工作日必须离车站步行十五分钟以内。周末必须离车站步行十分钟以内。", release=True)
    frames = view["semantic"]["turns"][-1]["frames"]
    assert [frame["destination_bound"]["time_scope"]["source"] for frame in frames] == ["工作日", "周末"]

    def turn(state, text):
        return hub.turn(state["session_id"], state["revision"], text, session_instance=state["session_instance"])

    vague = turn(view, "车站的步行上限改为十二分钟。")
    assert not vague["semantic"]["turns"][-1].get("destination_edit_candidates")
    qualified = turn(vague, "周末车站的步行上限改为十二分钟。")
    [edit] = qualified["semantic"]["turns"][-1]["destination_edit_candidates"]
    assert edit["prior_frame_id"] == frames[1]["id"]
    assert edit["time_scope"]["source"] == "周末"
    assert edit["authority"] == "NONE"
    assert not qualified["claims"] and qualified["analysis"] is None


def test_explicit_route_confirmation_and_revision_are_session_bound(tmp_path):
    from psychohistory.decision_conversation_api import create_conversation_root, invoke

    hub = create_conversation_root(tmp_path)

    def call(operation, state=None, **body):
        if state:
            body.update({key: state[key] for key in ("session_id", "session_instance", "revision")})
        return invoke(hub, operation, body, release=True)

    view = call("start", question="工作日必须离车站步行十五分钟以内。周末必须离车站步行十分钟以内。")
    weekday, weekend = view["semantic"]["turns"][-1]["frames"]
    assert not view["claims"]
    with pytest.raises(PermissionError):
        call("confirm_destination_bound", view, candidate_id=weekday["id"])
    before = view
    view = call("confirm_destination_bound", view, candidate_id=weekday["id"], confirmed=True)
    with pytest.raises(ValueError):
        call("confirm_destination_bound", before, candidate_id=weekend["id"], confirmed=True)
    view = call("confirm_destination_bound", view, candidate_id=weekend["id"], confirmed=True)
    weekday_claim, weekend_claim = view["claims"]
    assert weekday_claim["field"] != weekend_claim["field"]
    assert all(item["status"] == "USER_CONFIRMED" for item in view["claims"])
    view = call("turn", view, text="周末车站的步行上限改为十二分钟。")
    [edit] = view["semantic"]["turns"][-1]["destination_edit_candidates"]
    for wrong in (None, weekday_claim["id"]):
        with pytest.raises(ValueError):
            call("confirm_destination_bound", view, candidate_id=edit["destination"]["id"],
                 prior_claim_id=wrong, confirmed=True)
    view = call("confirm_destination_bound", view, candidate_id=edit["destination"]["id"],
                prior_claim_id=weekend_claim["id"], confirmed=True)
    updated = view["claims"][-1]
    assert updated["supersedes"] == weekend_claim["id"] and updated["value"] == "12"
    assert view["claims"][0]["status"] == "USER_CONFIRMED" and view["analysis"] is None
    view = call("withdraw_evidence", view, claim_ids=[updated["id"]], confirmed=True)
    assert [item["status"] for item in view["claims"]] == ["USER_CONFIRMED", "SUPERSEDED", "WITHDRAWN"]


def test_scoped_route_screen_uses_confirmed_bound_and_current_option(tmp_path):
    from psychohistory.decision_conversation_api import create_conversation_root, invoke

    hub = create_conversation_root(tmp_path)

    def call(operation, state=None, **body):
        if state:
            body.update({key: state[key] for key in ("session_id", "session_instance", "revision")})
        return invoke(hub, operation, body, release=True)

    view = call("start", question="我该选「方案甲」还是「方案乙」？周末必须离车站步行十分钟以内。")
    [frame] = [item for item in view["semantic"]["turns"][-1]["frames"] if "destination_bound" in item]
    view = call("confirm_destination_bound", view, candidate_id=frame["id"], confirmed=True)
    option_id = view["options"][0]["id"]
    view = call("confirm", view, option_ids=[option_id])
    [claim] = view["claims"]
    observation = {"destination": "车站", "time_scope": "周末",
                   "interval": {"lower": "9", "upper": "10", "unit": "minute",
                                "kind": "fact", "source": "周末实测步行区间"}}
    fields = {"bound_claim_id": claim["id"], "option_id": option_id, "observation": observation}
    with pytest.raises(PermissionError):
        call("evaluate_destination_bound", view, **fields)
    result = call("evaluate_destination_bound", view, confirmed=True, **fields)
    assert result["status"] == "CERTAIN_PASS" and result["authority"] == "NONE"
    assert result["revision"] == view["revision"] and view["analysis"] is None
    for changes in ({"time_scope": "工作日"}, {"destination": "诊所"}, {"all_options": True}):
        wrong = {**fields, "observation": {**observation, **changes}}
        assert call("evaluate_destination_bound", view, confirmed=True, **wrong)["status"] == "UNKNOWN"
    assert result["bound"]["value"] == "10"
    for lower, upper, status in (("10", "11", "POSSIBLE"), ("11", "12", "CERTAIN_FAIL")):
        changed = {**observation, "interval": {**observation["interval"], "lower": lower, "upper": upper}}
        replay = call("evaluate_destination_bound", view, confirmed=True, **{**fields, "observation": changed})
        assert replay["status"] == status and replay["dependency_sha256"] != result["dependency_sha256"]
    view = call("record_destination_observation", view, confirmed=True, option_id=option_id, observation=observation)
    observed = view["claims"][-1]
    linked = {**fields, "observation_claim_id": observed["id"]}
    assert call("evaluate_destination_bound", view, confirmed=True, **linked)["status"] == "CERTAIN_PASS"
    with pytest.raises(ValueError):
        call("record_destination_observation", view, confirmed=True, option_id=option_id, observation=observation)
    mismatched_source = {**observation, "interval": {**observation["interval"], "source": "另一条来源"}}
    assert call("evaluate_destination_bound", view, confirmed=True,
                **{**linked, "observation": mismatched_source})["status"] == "UNKNOWN"
    updated_observation = {**observation, "interval": {**observation["interval"], "lower": "11", "upper": "12"}}
    view = call("record_destination_observation", view, confirmed=True, option_id=option_id,
                observation=updated_observation, prior_claim_id=observed["id"])
    corrected = view["claims"][-1]
    assert corrected["supersedes"] == observed["id"]
    assert call("evaluate_destination_bound", view, confirmed=True, **linked)["status"] == "UNKNOWN"
    latest = {**linked, "observation": updated_observation, "observation_claim_id": corrected["id"]}
    assert call("evaluate_destination_bound", view, confirmed=True, **latest)["status"] == "CERTAIN_FAIL"
    view = call("withdraw_evidence", view, claim_ids=[corrected["id"]], confirmed=True)
    assert call("evaluate_destination_bound", view, confirmed=True, **latest)["status"] == "UNKNOWN"
    old = view
    view = call("withdraw_evidence", view, claim_ids=[claim["id"]], confirmed=True)
    assert call("evaluate_destination_bound", view, confirmed=True, **fields)["status"] == "UNKNOWN"
    with pytest.raises(ValueError):
        call("evaluate_destination_bound", old, confirmed=True, **fields)


def test_phase_narrowing_candidate_keeps_confirmed_source_and_blockers():
    hub = ConversationHub()
    view = hub.start("准确率必须不低于九成。", release=True)
    [original] = view["claims"]
    view = hub.confirm(view["session_id"], view["revision"], claim_ids=[original["id"]],
                       session_instance=view["session_instance"])
    text = "准确率的要求仅用于正式交付，试验阶段不套用这个底线。"
    view = hub.turn(view["session_id"], view["revision"], text, session_instance=view["session_instance"])
    [candidate] = view["semantic"]["turns"][-1]["scope_narrowing_candidates"]
    assert candidate["authority"] == "NONE"
    assert candidate["prior_claim_id"] == original["id"]
    assert candidate["prior_source_revision"] == original["source_revision"]
    for key, source in (("metric", "准确率"), ("included", "正式交付"), ("excluded", "试验阶段")):
        span = candidate[key]["span"]
        assert text[span["start"]:span["end"]] == candidate[key]["source"] == source
    view = hub.confirm(view["session_id"], view["revision"], accept_context=True,
                       session_instance=view["session_instance"])
    claim, scope = view["claims"]
    assert claim["id"] == original["id"] and claim["status"] == "USER_CONFIRMED"
    assert scope["status"] == "PROVISIONAL" and scope["prior_ids"] == [original["id"]]
    assert view["analysis"] is None
    assert view["semantic"]["blocking_obligations"]


def test_phase_scope_evaluation_rejects_stale_revision_and_withdrawn_source():
    from psychohistory.decision_conversation_api import invoke

    hub = ConversationHub()

    def call(operation, view=None, **params):
        if view:
            params.update({key: view[key] for key in ("session_id", "session_instance", "revision")})
        return invoke(hub, operation, params, release=True)

    view = call("start", question="准确率必须不低于九成。")
    [original] = view["claims"]
    view = call("confirm", view, claim_ids=[original["id"]])
    view = call("turn", view, text="准确率的要求仅用于正式交付，试验阶段不套用这个底线。")
    [proposal] = view["semantic"]["turns"][-1]["scope_narrowing_candidates"]

    def evaluate(state, phase, **overrides):
        request = {"candidate_id": proposal["id"], "phase": phase, "confirmed": True}
        return call("evaluate_scope_narrowing", state, **{**request, **overrides})

    with pytest.raises(PermissionError):
        evaluate(view, "正式交付", confirmed=False)
    results = [evaluate(view, phase) for phase in ("正式交付", "试验阶段", "准备阶段", "")]
    assert [result["status"] for result in results] == ["APPLIES", "EXCLUDED", "UNKNOWN", "UNKNOWN"]
    assert all(result["authority"] == "NONE" and result["revision"] == view["revision"] for result in results)
    assert len({result["dependency_sha256"] for result in results}) == len(results)
    assert evaluate(view, "正式交付") == results[0]
    assert evaluate(view, "正式交付", candidate_id="0" * 24)["reason"] == "CURRENT_SCOPE_CANDIDATE_REQUIRED"
    withdrawn = call("withdraw_evidence", view, claim_ids=[original["id"]], confirmed=True)
    with pytest.raises(ValueError, match="此会话已更新"):
        evaluate(view, "正式交付")
    assert evaluate(withdrawn, "正式交付")["reason"] == "CURRENT_BASE_CONSTRAINT_REQUIRED"
    assert withdrawn["analysis"] is None
    assert withdrawn["semantic"]["blocking_obligations"]
    advanced = call("turn", withdrawn, text="我还要核对预算。")
    assert evaluate(advanced, "试验阶段")["reason"] == "CURRENT_SCOPE_CANDIDATE_REQUIRED"


def test_confirmed_phase_scope_records_lineage_without_releasing_gate():
    from psychohistory.decision_conversation_api import invoke

    hub = ConversationHub()

    def call(operation, view=None, **params):
        if view:
            params.update({key: view[key] for key in ("session_id", "session_instance", "revision")})
        return invoke(hub, operation, params, release=True)

    view = call("start", question=(
        "我该选「方案甲」，还是「方案乙」？方案甲每周到岗1天，方案乙每周到岗2天。我每周最多到岗2天。"
        "准确率必须不低于九成。"
    ))
    [original] = [claim for claim in view["claims"] if claim["field"] == "accuracy_min"]
    view = call("confirm", view, claim_ids=[claim["id"] for claim in view["claims"]],
                option_ids=[option["id"] for option in view["options"]], accept_context=True)
    assert view["analysis"] is not None
    correction = "准确率的要求仅用于正式交付，试验阶段不套用这个底线。"
    view = call("turn", view, text=correction)
    [proposal] = view["semantic"]["turns"][-1]["scope_narrowing_candidates"]
    args = {"candidate_id": proposal["id"], "prior_claim_id": original["id"]}
    with pytest.raises(PermissionError):
        call("confirm_scope_narrowing", view, **args)
    with pytest.raises(ValueError):
        call("confirm_scope_narrowing", view, **{**args, "prior_claim_id": "0" * 32}, confirmed=True)
    saved = call("confirm_scope_narrowing", view, **args, confirmed=True)
    prior, scope = saved["claims"][-2:]
    assert prior["id"] == original["id"] and prior["status"] == "USER_CONFIRMED"
    assert scope["kind"] == "scope_narrowing" and scope["status"] == "USER_CONFIRMED"
    assert scope["source"] == correction and scope["supersedes"] is None
    assert scope["metadata"]["scope_narrowing"] == {
        "candidate_id": proposal["id"], "prior_claim_id": original["id"],
        "prior_source_revision": original["source_revision"], "excluded": "试验阶段", "origin_status": "USER_CONFIRMED",
    }
    saved = call("confirm", saved, accept_context=True)
    assert saved["analysis"] is None and saved["semantic"]["blocking_obligations"]
    with pytest.raises(ValueError):
        call("confirm_scope_narrowing", saved, **args, confirmed=True)
    withdrawn = call("withdraw_evidence", saved, confirmed=True, claim_ids=[scope["id"]])
    assert withdrawn["claims"][-1]["status"] == "WITHDRAWN"
    assert withdrawn["claims"][-2]["status"] == "USER_CONFIRMED"
    assert not withdrawn["semantic"]["blocking_obligations"]
    assert [item["status"] for item in withdrawn["analysis"]["feasibility"]] == ["UNRESOLVED", "UNRESOLVED"]


def test_provisional_phase_revision_requires_explicit_scope_and_original_exact_value():
    from psychohistory.decision_conversation_api import invoke

    hub = ConversationHub()

    def call(operation, view=None, **params):
        if view:
            params.update({key: view[key] for key in ("session_id", "session_instance", "revision")})
        return invoke(hub, operation, params, release=True)

    initial = call("start", question=(
        "我想在「方案甲」和「方案乙」之间选一个。方案甲：准确率95%。方案乙：准确率85%。准确率必须不低于90%。"
    ))
    [prior] = [item for item in initial["claims"] if item["field"] == "accuracy_min"]
    text = "准确率的要求仅用于正式交付，试验阶段不套用这个底线。"
    view = call("turn", initial, text=text)
    [proposal] = view["semantic"]["turns"][-1]["scope_narrowing_candidates"]
    [scope] = [item for item in view["claims"] if item["field"] == "scope_narrowing:accuracy_min"]
    assert proposal["prior_status"] == "PROVISIONAL" and proposal["prior_claim_id"] == prior["id"]
    assert scope["status"] == "PROVISIONAL" and scope["prior_ids"] == [prior["id"]]
    assert scope["source"] == text and scope["supersedes"] is None
    for target in (prior, scope):
        with pytest.raises(ValueError):
            call("confirm", view, claim_ids=[target["id"]])
    with pytest.raises(ValueError):
        call("confirm", view, claim_ids=[scope["id"]], dismiss_claim_ids=[prior["id"]])
    assert view["summary"]["focus"] is None
    unchanged = call("turn", view, text="对。")
    assert unchanged["claims"] == view["claims"] and unchanged["analysis"] is None
    assert unchanged["summary"]["focus"] is None

    view = unchanged
    args = {"candidate_id": proposal["id"], "prior_claim_id": prior["id"], "confirmed": True}
    with pytest.raises(PermissionError):
        call("confirm_scope_narrowing", view, **args)
    qualified = call("confirm_scope_narrowing", view, **args, confirm_prior_value=True)
    [current] = [item for item in qualified["claims"]
                 if item["field"] == "scope_narrowing:accuracy_min" and item["status"] == "USER_CONFIRMED"]
    assert current["prior_ids"] == [prior["id"]] and current["supersedes"] is None
    verified = next(item for item in qualified["claims"] if item["id"] == prior["id"])
    assert (verified["value"], verified["unit"], verified["operator"]) == ("0.9", "ratio", ">=")

    verified = call("confirm", qualified, accept_context=True,
                    claim_ids=[item["id"] for item in qualified["claims"] if item["status"] == "PROVISIONAL"],
                    option_ids=[item["id"] for item in qualified["options"]])
    assert verified["analysis"] is None
    with pytest.raises(ValueError):
        call("confirm_scope_phase", verified, scope_claim_id=current["id"], phase="未核对的阶段", confirmed=True)
    for phase, expected in (("正式交付", {"方案甲": "ACCEPT", "方案乙": "REJECT"}),
                            ("试验阶段", {"方案甲": "ACCEPT", "方案乙": "ACCEPT"})):
        verified = call("confirm_scope_phase", verified, scope_claim_id=current["id"], phase=phase, confirmed=True)
        assert {item["label"]: item["status"] for item in verified["analysis"]["feasibility"]} == expected
    competing = call("turn", verified, text="准确率必须不低于92%。")
    scope = next(item for item in competing["claims"] if item["id"] == current["id"])
    assert scope["status"] == "USER_CONFIRMED" and not scope["scope_confirmation_available"]
    assert competing["analysis"] is None
    with pytest.raises(ValueError):
        call("confirm_scope_phase", competing, scope_claim_id=current["id"], phase="正式交付", confirmed=True)


@pytest.mark.parametrize("compatible", [True, False])
def test_exact_shared_phase_projects_only_compatible_confirmed_constraints(compatible):
    hub = ConversationHub()
    view = hub.start(
        "我想在「方案甲」和「方案乙」之间选一个。方案甲：准确率95%。方案乙：准确率85%。"
        "准确率必须不低于90%。预算不能超过六百元。", release=True,
    )

    def invoke_now(method, **values):
        return method(view["session_id"], view["revision"], session_instance=view["session_instance"], **values)

    for field, label in (("accuracy_min", "准确率"), ("cost_max", "预算")):
        included, excluded = (("正式交付", "试验阶段") if field == "accuracy_min" or compatible
                              else ("正式上线", "内部试运行"))
        view = invoke_now(hub.turn, text=f"{label}的要求仅用于{included}，{excluded}不套用这个底线。")
        [review] = view["semantic"]["turns"][-1]["scope_narrowing_candidates"]
        assert review["field"] == field
        view = invoke_now(hub.confirm_scope_narrowing, candidate_id=review["id"],
                          prior_claim_id=review["prior_claim_id"], confirmed=True, confirm_prior_value=True)
    view = invoke_now(hub.confirm, accept_context=True, option_ids=[item["id"] for item in view["options"]],
                      claim_ids=[item["id"] for item in view["claims"] if item["status"] == "PROVISIONAL"])
    assert view["analysis"] is None
    accuracy = next(item for item in view["claims"] if item["field"] == "scope_narrowing:accuracy_min")
    for phase, expected in (("正式交付", {"talk-accuracy_min", "talk-cost_max"}), ("试验阶段", set())):
        view = invoke_now(hub.confirm_scope_phase, scope_claim_id=accuracy["id"], phase=phase, confirmed=True)
        if compatible:
            assert view["analysis"] and {item["id"] for item in view["state"]["constraints"]} == expected
        else:
            assert view["analysis"] is None
            assert any("内部试运行" in item["source"] for item in view["semantic"]["blocking_obligations"])


@pytest.mark.parametrize(("field", "metric", "readings", "original", "changes", "final"), [
    ("accuracy_min", "准确率", "方案甲：准确率95%。方案乙：准确率85%。", "准确率必须不低于90%。",
     ("准确率下限改为92%。", "准确率必须不低于82%。"), "0.82"),
    ("duration_walk_max", "步行上限", "方案甲：步行时间为八分钟。方案乙：步行时间为十二分钟。",
     "步行时间最多十分钟。", ("步行上限改为9分钟。", "步行上限改为12分钟。"), "12"),
])
def test_explicit_phase_rebind_traces_current_threshold_and_restarts_screening(
        field, metric, readings, original, changes, final, tmp_path):
    from psychohistory.decision_conversation_api import Correction
    from psychohistory.decision_records import DecisionRecords

    records = DecisionRecords(tmp_path / "decisions")
    hub = ConversationHub(records=records)
    view = hub.start("我想在「方案甲」和「方案乙」之间选一个。" + readings + original, release=True)

    def perform(method, **values):
        return method(view["session_id"], view["revision"], session_instance=view["session_instance"], **values)

    source = f"{metric}的要求仅用于正式交付，试验阶段不套用这个底线。"
    view = perform(hub.turn, text=source)
    [candidate] = view["semantic"]["turns"][-1]["scope_narrowing_candidates"]
    threshold_id = original_id = candidate["prior_claim_id"]
    view = perform(hub.confirm_scope_narrowing, candidate_id=candidate["id"], prior_claim_id=original_id,
                   confirmed=True, confirm_prior_value=True)
    [scope] = [claim for claim in view["claims"] if claim["kind"] == "scope_narrowing"]
    view = perform(hub.confirm, accept_context=True, option_ids=[item["id"] for item in view["options"]],
                   claim_ids=[item["id"] for item in view["claims"] if item["status"] == "PROVISIONAL"])
    view = perform(hub.confirm_scope_phase, scope_claim_id=scope["id"], phase="正式交付", confirmed=True)
    assert [item["status"] for item in view["analysis"]["feasibility"]] == ["ACCEPT", "REJECT"]

    for text in changes:
        view = perform(hub.turn, text=text)
        [draft] = [item for item in view["claims"] if item["field"] == field and item["status"] == "PROVISIONAL"]
        assert draft["prior_ids"] == [threshold_id] and view["analysis"] is None
        with pytest.raises(ValueError):
            perform(hub.rebind_scope_narrowing, scope_claim_id=scope["id"], replacement_claim_id=draft["id"],
                    confirmed=True)
        view = perform(hub.confirm, accept_context=True,
                       corrections=[Correction(claim_id=draft["id"], supersedes=threshold_id)])
        threshold_id = draft["id"]
        assert view["analysis"] is None and "scope_phase" not in view

    with pytest.raises(ValueError):
        perform(hub.rebind_scope_narrowing, scope_claim_id=scope["id"], replacement_claim_id=original_id, confirmed=True)
    with pytest.raises(PermissionError):
        perform(hub.rebind_scope_narrowing, scope_claim_id=scope["id"], replacement_claim_id=threshold_id, confirmed=False)
    with pytest.raises(ValueError):
        perform(hub.confirm_scope_phase, scope_claim_id=scope["id"], phase="正式交付", confirmed=True)
    current_scope = next(item for item in view["claims"] if item["id"] == scope["id"])
    assert current_scope["scope_rebind_claim_id"] == threshold_id and not current_scope["scope_confirmation_available"]
    view = perform(hub.rebind_scope_narrowing, scope_claim_id=scope["id"], replacement_claim_id=threshold_id, confirmed=True)
    [rebound] = [item for item in view["claims"] if item["kind"] == "scope_narrowing" and item["status"] == "USER_CONFIRMED"]
    assert rebound["source"] == source and rebound["source_revision"] == scope["source_revision"]
    assert rebound["supersedes"] == scope["id"] and rebound["prior_ids"] == [threshold_id]
    assert view["analysis"] is None and "scope_phase" not in view
    for phase, expected in (("正式交付", [final]), ("试验阶段", [])):
        view = perform(hub.confirm_scope_phase, scope_claim_id=rebound["id"], phase=phase, confirmed=True)
        assert [item["status"] for item in view["analysis"]["feasibility"]] == ["ACCEPT", "ACCEPT"]
        assert [item["threshold"] for item in view["state"]["constraints"] if item["id"] == f"talk-{field}"] == expected
    epoch = records.grant()["epoch"]
    saved = perform(hub.save, epoch=epoch, save_confirmed=True)
    [snapshot] = DecisionRecords(records.root).get(epoch, saved["decision_id"])["snapshots"]
    conversation = snapshot["analysis"]["conversation"]
    assert conversation["scope_phase"] == {"scope_claim_id": rebound["id"], "phase": "试验阶段"}
    assert {rebound["id"], threshold_id} <= {item["id"] for item in conversation["confirmed_sources"]}
    history = {item["id"]: item for item in conversation["evidence_history"]}
    assert history[scope["id"]]["status"] == history[original_id]["status"] == "SUPERSEDED"
    view = perform(hub.withdraw_evidence, claim_ids=[threshold_id], confirmed=True)
    assert view["analysis"] is None and "scope_phase" not in view
    with pytest.raises(ValueError):
        perform(hub.rebind_scope_narrowing, scope_claim_id=rebound["id"], replacement_claim_id=threshold_id, confirmed=True)


def test_scope_confirmation_holds_coexisting_drafts_and_rejects_masked_source():
    hub = ConversationHub()
    view = hub.start("准确率必须不低于90%。", release=True)

    def invoke_now(method, **values):
        return method(view["session_id"], view["revision"], session_instance=view["session_instance"], **values)

    view = invoke_now(hub.turn, text="记录「设备」的「清洁次数」为两次。")
    cleaning = next(item for item in view["claims"] if item["subject"] == "设备")
    view = invoke_now(hub.confirm, claim_ids=[cleaning["id"]])
    change = "准确率的要求仅用于正式交付，试验阶段不套用这个底线。"
    view = invoke_now(hub.turn, text="这条预算更正是小林转述的\n" + change)
    assert not any(item["kind"] == "scope_narrowing" for item in view["claims"])
    view = invoke_now(hub.turn, text=change)
    [draft] = [item for item in view["claims"] if item["kind"] == "scope_narrowing"]
    assert draft["scope_confirmation_available"]
    view = invoke_now(hub.turn, text="撤回「设备」的「清洁次数」。")
    assert view["summary"]["focus"] == "confirm_withdrawal:" + cleaning["id"]
    view = invoke_now(hub.turn, text="对。")
    assert next(item for item in view["claims"] if item["id"] == cleaning["id"])["status"] == "WITHDRAWN"
    view = invoke_now(hub.turn, text="准确率必须不低于92%。")
    [draft] = [item for item in view["claims"] if item["kind"] == "scope_narrowing"]
    assert draft["status"] == "PROVISIONAL" and not draft["scope_confirmation_available"]


@pytest.mark.parametrize(("second_cost", "included_status"), [
    ("方案乙费用为六百元。", "REJECT"),
    ("", "UNRESOLVED"),
])
def test_phase_projection_applies_budget_only_in_confirmed_included_phase(tmp_path, second_cost, included_status):
    from psychohistory.decision_conversation_api import invoke

    from psychohistory.decision_records import DecisionRecords

    hub = ConversationHub(records=DecisionRecords(tmp_path))

    def call(operation, view=None, **params):
        if view:
            params.update({key: view[key] for key in ("session_id", "session_instance", "revision")})
        return invoke(hub, operation, params, release=True)

    view = call("start", question=(
        f"我该选「方案甲」，还是「方案乙」？方案甲费用为四百元。{second_cost}预算五百元以内。"
    ))
    [original] = [item for item in view["claims"] if item["field"] == "cost_max"]
    view = call("confirm", view, claim_ids=[item["id"] for item in view["claims"]],
                option_ids=[item["id"] for item in view["options"]], accept_context=True)
    view = call("turn", view, text="预算这项底线只用于正式交付，试验阶段不适用。")
    [proposal] = view["semantic"]["turns"][-1]["scope_narrowing_candidates"]
    view = call("confirm_scope_narrowing", view, candidate_id=proposal["id"],
                prior_claim_id=original["id"], confirmed=True)
    view = call("confirm", view, accept_context=True)
    scope_id = view["claims"][-1]["id"]
    assert view["analysis"] is None

    def set_phase(state, phase):
        return call("confirm_scope_phase", state, scope_claim_id=scope_id, phase=phase, confirmed=True)

    with pytest.raises(PermissionError):
        call("confirm_scope_phase", view, scope_claim_id=scope_id, phase="正式交付")
    included = set_phase(view, "正式交付")
    assert [item["status"] for item in included["analysis"]["feasibility"]] == ["ACCEPT", included_status]
    excluded = set_phase(included, "试验阶段")
    assert [item["status"] for item in excluded["analysis"]["feasibility"]] == ["ACCEPT", "ACCEPT"]
    epoch = hub.records.grant()["epoch"]
    saved = call("save", excluded, epoch=epoch, save_confirmed=True)
    [snapshot] = hub.records.get(epoch, saved["decision_id"])["snapshots"]
    assert snapshot["analysis"]["conversation"]["scope_phase"] == {"scope_claim_id": scope_id, "phase": "试验阶段"}
    bases = snapshot["analysis"]["conversation"]["confirmed_sources"]
    assert {original["id"], scope_id} <= {item["id"] for item in bases}
    unknown = set_phase(excluded, "准备阶段")
    with pytest.raises(ValueError, match="完成当前分析"):
        call("save", unknown, epoch=epoch, save_confirmed=True)
    with pytest.raises(ValueError, match="此会话已更新"):
        call("save", excluded, epoch=epoch, save_confirmed=True)
    assert unknown["analysis"] is None and unknown["semantic"]["blocking_obligations"]
    excluded = set_phase(unknown, "试验阶段")
    unrelated = call("turn", excluded, text="必须拿到单位盖章。")
    unrelated = call("confirm", unrelated, accept_context=True)
    blocked = set_phase(unrelated, "试验阶段")
    assert blocked["analysis"] is None
    assert [item["source"] for item in blocked["semantic"]["blocking_obligations"]] == ["必须拿到单位盖章"]
    withdrawn = call("withdraw_evidence", blocked, claim_ids=[scope_id], confirmed=True)
    assert withdrawn["analysis"] is None
    assert len(withdrawn["semantic"]["blocking_obligations"]) > 1


@pytest.mark.parametrize("text", [
    "「本月预算500元以内，或者下月提供接送才考虑」只是举例。",
    "本月预算500元以内，或者下月提供接送才考虑，这只是举例。",
])
def test_budget_example_keeps_obligation_without_option_labels(text):
    from psychohistory.decision_language import interpret

    result = interpret(text, compose=True)
    assert result["options"] == []
    assert result["semantic"]["obligations"]
    view = ConversationHub().start(text + "我该选「方案甲」，还是「方案乙」？", release=True)
    assert [option["label"] for option in view["options"]] == ["方案甲", "方案乙"]


@pytest.mark.parametrize(("text", "reason", "condition", "reference"), [
    ("我要求预算500元以内，或者提供接送。", "VERIFY_EXPRESSION", None, None),
    ("小林说预算500元以内，或者提供接送。", "VERIFY_SUBJECT", None, "小林"),
    ("如果场地远，预算500元以内，或者提供接送。", "VERIFY_CONDITION", "如果场地远", None),
    ("小林说如果场地远，预算500元以内，或者提供接送。", "VERIFY_SUBJECT", "如果场地远", "小林"),
    ("我要求预算1,500元以内，或者提供接送。", "VERIFY_EXPRESSION", None, None),
    ("预算1，500元以内，或者提供接送。", "VERIFY_EXPRESSION", None, None),
    ("我要求预算500元以内或者提供接送。", "VERIFY_EXPRESSION", None, None),
    ("我要求预算500元以内，或者提供接送，其他要求照旧。", "VERIFY_EXPRESSION", None, None),
    ("小林表示：预算500元以内，或者提供接送。", "VERIFY_SUBJECT", None, "小林"),
    ("如果场地远，我要求预算500元以内，或者提供接送。", "VERIFY_CONDITION", "如果场地远", None),
    ("小林说如果场地远，我要求预算500元以内，或者提供接送。", "VERIFY_SUBJECT", "如果场地远", "小林"),
    ("预算500元以内，或许有接送才考虑。", "VERIFY_EXPRESSION", None, None),
    ("预算500元以内，或者提供接送，或者报销车费。", "VERIFY_EXPRESSION", None, None),
    ("预算500元以内，或者提供接送，然后比较两家。", "VERIFY_EXPRESSION", None, None),
    ("总预算上限为500元，或者采用‘提供接送，报销车费’方案。", "VERIFY_EXPRESSION", None, None),
    ("预算最多500元以内，或者采用‘接送，报销’方案。", "VERIFY_EXPRESSION", None, None),
    ("要么预算500元以内、要么提供接送。", "VERIFY_EXPRESSION", None, None),
    ("小林说预算不超过500元，或者承诺‘提供接送。也能报销车费。’。", "VERIFY_SUBJECT", None, "小林"),
    ("如果场地远，预算≤500元，或者提供接送。", "VERIFY_CONDITION", "如果场地远", None),
    ("小林说预算500元以内，或者提供接送，但我要求预算600元以内，前提是可以退款。", "VERIFY_SUBJECT", None, "小林"),
])
def test_prefixed_budget_alternative_cannot_confirm_one_branch(text, reason, condition, reference):
    hub = ConversationHub()
    view = hub.start("我该选「方案甲」，还是「方案乙」？方案甲费用为四百元。方案乙费用为一千七百元。", release=True)
    prior_claims = {item["id"] for item in view["claims"]}
    view = hub.turn(view["session_id"], view["revision"], text, session_instance=view["session_instance"])
    assert not any(item["field"] in {"cost", "cost_max"} and item["id"] not in prior_claims for item in view["claims"])
    [obligation] = view["semantic"]["turns"][-1]["obligations"]
    assert obligation["source"] == text[:-1] and obligation["reason"] == reason
    assert obligation["condition"] == condition and obligation["reference"] == reference
    span = obligation["span"]
    assert text[span["start"]:span["end"]] == obligation["source"]
    view = hub.confirm(view["session_id"], view["revision"], accept_context=True,
                       claim_ids=[item["id"] for item in view["claims"] if item["status"] == "PROVISIONAL"],
                       option_ids=[item["id"] for item in view["options"]], session_instance=view["session_instance"])
    assert view["analysis"] is None


@pytest.mark.parametrize(("alternative", "reset", "reason"), [
    ("小林说预算500元以内，或者提供接送", "但我要求预算600元以内", "VERIFY_SUBJECT"),
    ("小林说预算500元以内，或者提供接送", "但我要求预算不超过600元", "VERIFY_SUBJECT"),
    ("预算500元以内，或者提供接送，或者报销车费", "但我要求预算600元以内", "VERIFY_EXPRESSION"),
    ("要么总预算500元以内，要么提供接送", "但我要求预算600元以内", "VERIFY_EXPRESSION"),
])
def test_same_sentence_budget_alternative_preserves_independent_budget(alternative, reset, reason):
    hub = ConversationHub()
    text = f"{alternative}，{reset}。"
    view = hub.start(text, release=True)
    [bound] = [item for item in view["claims"] if item["field"] == "cost_max"]
    assert bound["value"] == "600"
    obligations = view["semantic"]["turns"][-1]["obligations"]
    assert [(item["source"], item["reason"]) for item in obligations] == [
        (alternative, reason),
        (reset, "AWAITING_CONFIRMATION"),
    ]
    for item in obligations:
        assert text[item["span"]["start"]:item["span"]["end"]] == item["source"]
    confirmed = hub.confirm(view["session_id"], view["revision"], claim_ids=[bound["id"]],
                            session_instance=view["session_instance"])
    assert next(item for item in confirmed["claims"] if item["id"] == bound["id"])["status"] == "USER_CONFIRMED"
    assert confirmed["analysis"] is None


def test_budget_alternative_retains_prior_written_contract_obligation():
    text = '我务必签署书面合同，总预算500元以内，或者采用“接送，报销”方案。'
    view = ConversationHub().start(text, release=True)
    assert not any(item["field"] in {"cost", "cost_max"} for item in view["claims"])
    obligations = view["semantic"]["turns"][-1]["obligations"]
    assert [(item["source"], item["reason"]) for item in obligations] == [
        ("我务必签署书面合同", "VERIFY_BOUND"),
        ('总预算500元以内，或者采用“接送，报销”方案', "VERIFY_EXPRESSION"),
    ]
    for item in obligations:
        assert text[item["span"]["start"]:item["span"]["end"]] == item["source"]


@pytest.mark.parametrize("leading", ["必须取得纸质发票", "必须签书面合同，必须核实退款"])
def test_interior_budget_alternative_keeps_independent_prior_obligations(leading):
    alternative = "预算500元以内，或者提供接送"
    text = f"{leading}，{alternative}。"
    view = ConversationHub().start(text, release=True)
    assert not any(item["field"] in {"cost", "cost_max"} for item in view["claims"])
    obligations = view["semantic"]["turns"][-1]["obligations"]
    assert [(item["source"], item["reason"]) for item in obligations] == [
        *((source, "VERIFY_BOUND") for source in leading.split("，")),
        (alternative, "VERIFY_EXPRESSION"),
    ]


@pytest.mark.parametrize(("actor", "reporting_cue"), [(None, ""), ("中介", "说"), ("小林", "说"), ("小林", "转述")])
def test_interior_budget_alternative_retains_guarded_reset_and_exact_relation(actor, reporting_cue):
    alternative = "预算500元以内，或者提供接送，但我要求预算600元以内"
    guard = f"{actor}{reporting_cue}如果场地远" if actor else "如果场地远"
    text = f"🧭。{guard}，必须核实退款，{alternative}。"
    view = ConversationHub().start(text, release=True)
    assert not any(item["field"] in {"cost", "cost_max"} for item in view["claims"])
    turn = view["semantic"]["turns"][-1]
    assert any(item["source"] == "必须核实退款" for item in turn["obligations"])
    [obligation] = [item for item in turn["obligations"] if item["source"] == alternative]
    assert obligation["condition"] == guard and obligation["reference"] == actor
    [link] = [item for item in turn["relations"] if item["kind"] == "condition" and item["target"]["source"] == alternative]
    assert link["guard"]["source"] == guard and link["authority"] == "NONE"
    for anchor in (link["guard"], link["target"]):
        assert text[anchor["span"]["start"]:anchor["span"]["end"]] == anchor["source"]
    if actor:
        [report] = [item for item in turn["relations"] if item["kind"] == "attribution" and
                    item["target"]["source"] == alternative]
        anchor = report["actor"]
        assert anchor["source"] == actor and text[anchor["span"]["start"]:anchor["span"]["end"]] == actor


def test_interior_budget_alternative_can_confirm_independent_reset():
    hub = ConversationHub()
    text = "必须取得纸质发票，预算500元以内，或者提供接送，但我要求预算600元以内。"
    view = hub.start(text, release=True)
    [bound] = [item for item in view["claims"] if item["field"] == "cost_max"]
    assert bound["value"] == "600"
    confirmed = hub.confirm(view["session_id"], view["revision"], claim_ids=[bound["id"]],
                            session_instance=view["session_instance"])
    assert next(item for item in confirmed["claims"] if item["id"] == bound["id"])["status"] == "USER_CONFIRMED"
    assert confirmed["analysis"] is None


def test_direct_budget_alternative_does_not_detach_reset_from_condition():
    text = "如果场地远，预算500元以内，或者提供接送，但我要求预算600元以内。"
    view = ConversationHub().start(text, release=True)
    assert not any(item["field"] == "cost_max" for item in view["claims"])
    [obligation] = view["semantic"]["turns"][-1]["obligations"]
    assert obligation["source"] == text[:-1] and obligation["condition"] == "如果场地远"
