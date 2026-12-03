from hashlib import sha256
from pathlib import Path

import pytest

from psychohistory.decision_conversation import ConversationHub
from psychohistory.decision_conversation_api import invoke
from psychohistory.decision_parser_registry import RawTurn, _ground
from psychohistory.decision_structured_language import load_candidate


def call(hub, operation, view=None, **fields):
    if view:
        fields.update({key: view[key] for key in ("session_id", "session_instance", "revision")})
    return invoke(hub, operation, fields, release=True)


def assert_original_anchor(anchor, raw):
    first, last = (anchor["span"][key] for key in ("start", "end"))
    digest = sha256(raw.encode()).hexdigest()
    assert raw[first:last] == anchor["source"]
    assert anchor["id"] == sha256(f"{digest}:{first}:{last}".encode()).hexdigest()[:24]


@pytest.mark.parametrize(("original", "declaration", "value", "unit", "period"), [
    ("南区仓储费用最多五百。", "南区仓储费用的币种为加元。", "500", "CAD", None),
    ("灯架维修费用每月最高二百。", "灯架维修费用的币种是港元。", "200", "HKD", "month"),
    ("新工厂的租金每月不超过五百。", "新工厂的租金的币种为日元。", "500", "JPY", "month"),
    ("黄仓的包裹重量最多30。", "黄仓的包裹重量的计量单位为公斤。", "30", "kilogram", None),
    ("园区的运输距离至多120。", "园区的运输距离单位为公里。", "120", "kilometer", None),
    ("蓝厅的单次时长最多十五。", "蓝厅的单次时长的计量单位为小时。", "15", "hour", "event"),
    ("南区仓储费用最多0.25。", "南区仓储费用的币种为加元。", "0.25", "CAD", None),
    ("按摩费用最多五百。", "按摩费用的币种为加元。", "500", "CAD", None),
    ("按钮维修费用最多五百。", "按钮维修费用的币种为加元。", "500", "CAD", None),
    ("工作台每次维护费用最多五百。", "工作台每次维护费用的币种为加元。", "500", "CAD", "event"),
    ("黄仓的包裹重量不得超过30。", "黄仓的包裹重量的计量单位为公斤。", "30", "kilogram", None),
    ("黄仓的包裹重量不能低于30。", "黄仓的包裹重量的计量单位为公斤。", "30", "kilogram", None),
])
def test_follows_exact_named_property_across_money_duration_length_and_mass(original, declaration, value, unit, period):
    hub = ConversationHub()
    start = call(hub, "start", question=original)
    view = call(hub, "turn", start, text=declaration)
    review = view["semantic"]["turns"][-1]["named_unit_review"]
    assert (review["value"], review["unit"], review["period"]) == (value, unit, period)
    assert (review["authority"], review["status"]) == ("NONE", "REVIEW_REQUIRED")
    assert review["original"]["target"]["source"] == review["declaration"]["target"]["source"]
    assert view["analysis"] is None and not any(c["status"] == "USER_CONFIRMED" for c in view["claims"])
    for side, raw, revision in (("original", original, start["revision"]), ("declaration", declaration, view["revision"])):
        source = review[side]
        assert source["raw_sha256"] == sha256(raw.encode()).hexdigest() and source["revision"] == revision
        for item in source.values():
            if isinstance(item, dict):
                assert_original_anchor(item, raw)


@pytest.mark.parametrize(("original", "declaration"), [
    ("南区仓储费用最多五百。", "币种为加元。"),
    ("南区仓储费用最多五百。", "南区仓储费用的币种为元。"),
    ("南区仓储费用最多五百。", "北区仓储费用的币种为加元。"),
    ("南区仓储费用最多五百。", "南区仓储费用的币种为加元吗？"),
    ("南区仓储费用最多五百。", "南区仓储费用的币种为加元，另一个预算用人民币。"),
    ("南区仓储费用最多五百。", "南区仓储费用的计量单位为厘米。"),
    ("南区仓储费用最多五百美元。", "南区仓储费用的币种为加元。"),
    ("南区仓储费用最多五百吗？", "南区仓储费用的币种为加元。"),
    ("供应商说，南区仓储费用最多五百。", "南区仓储费用的币种为加元。"),
    ("据传南区仓储费用最多五百。", "据传南区仓储费用的币种为加元。"),
    ("我猜想南区仓储费用最多五百。", "我猜想南区仓储费用的币种为加元。"),
    ("南区仓储费用最多“500.25”。", "南区仓储费用的币种为加元。"),
    ("南区仓储费用最多.25。", "南区仓储费用的币种为加元。"),
    ("南区仓储费用最多充抵五百。", "南区仓储费用的币种为加元。"),
    ("截至月底前南区仓储费用最多五百。", "南区仓储费用的币种为加元。"),
    ("南区仓储费用不可低于五百。", "南区仓储费用的币种为加元。"),
    ("南区仓储费用至少低于五百。", "南区仓储费用的币种为加元。"),
    ("南区仓储费用最多每平方米五百。", "南区仓储费用的币种为加元。"),
    ("每晚南区仓储费用最多五百。", "南区仓储费用的币种为加元。"),
    ("南区仓储费用按年度最多五百。", "南区仓储费用按年度的币种为加元。"),
    ("月均南区仓储费用最多五百。", "月均南区仓储费用的币种为加元。"),
    ("客户要求南区仓储费用最多五百。", "客户要求南区仓储费用的币种为加元。"),
    ("委员会规定设备运输距离至多85。", "委员会规定设备运输距离单位为公里。"),
    ("南区仓储费用最多三百，北区仓储费用最多四百。", "南区仓储费用的币种为加元。"),
    ("南区仓储费用每季度最多五百。", "南区仓储费用的币种为加元。"),
    ("园区的运输距离至多120。", "园区的运输距离单位为分钟。"),
    ("水箱的水量最多四点五。", "水箱的水量单位为小时。"),
    ("暂定南区仓储费用最多五百。", "暂定南区仓储费用的币种为加元。"),
    ("站长通知南区仓储费用最多五百。", "站长通知南区仓储费用的币种为加元。"),
    ("客户告知南区仓储费用最多五百。", "客户告知南区仓储费用的币种为加元。"),
    ("临时拟订南区仓储费用最多五百。", "临时拟订南区仓储费用的币种为加元。"),
    ("口头承诺南区仓储费用最多五百。", "口头承诺南区仓储费用的币种为加元。"),
    ("疑似南区仓储费用最多五百。", "疑似南区仓储费用的币种为加元。"),
])
def test_unresolved_targets_speakers_dimensions_and_ranges_do_not_produce_review(original, declaration):
    hub = ConversationHub()
    start = call(hub, "start", question=original)
    view = call(hub, "turn", start, text=declaration)
    assert "named_unit_review" not in view["semantic"]["turns"][-1]


def test_cross_turn_readback_does_not_reuse_superseded_or_interrupted_original():
    hub = ConversationHub()
    declaration = "南区仓储费用的币种为加元。"
    view = call(hub, "start", question="南区仓储费用最多五百。")
    interrupted = call(hub, "turn", view, text="先不看这条费用。")
    later = call(hub, "turn", interrupted, text=declaration)
    assert "named_unit_review" not in later["semantic"]["turns"][-1]

    view = call(hub, "start", question="南区仓储费用最多五百。")
    typed = call(hub, "confirm", view, accept_context=True)
    intervened = call(hub, "turn", typed, text=declaration)
    assert "named_unit_review" not in intervened["semantic"]["turns"][-1]

    view = call(hub, "start", question="南区仓储费用最多五百。")
    replacement = call(hub, "turn", view, text="南区仓储费用最多六百。")
    confirmed = call(hub, "turn", replacement, text=declaration)
    result = confirmed["semantic"]["turns"][-1]["named_unit_review"]
    assert result["value"] == "600" and result["original"]["revision"] == replacement["revision"]


@pytest.mark.parametrize(("target", "declaration", "unit"), [
    ("北区仓储费用", "的币种为加元。", "CAD"),
    ("方案二的包裹重量", "的计量单位为公斤。", "kilogram"),
    ("蓝厅的单次时长", "的计量单位为秒。", "second"),
    ("园边的运输距离", "的计量单位为米。", "meter"),
])
@pytest.mark.parametrize(("operator", "comparison"), [("最多", "<="), ("至少", ">="), ("必须低于", "<")])
def test_short_han_scalars_reach_named_readback_without_inheriting_a_unit(target, declaration, unit,
                                                                       operator, comparison):
    hub = ConversationHub()
    for literal, value in (("零", "0"), ("一", "1"), ("二", "2"), ("两", "2"), ("七", "7"), ("九", "9")):
        original = f"{target}{operator}{literal}。"
        before = call(hub, "start", question=original)
        assert "named_unit_review" not in before["semantic"]["turns"][-1]
        view = call(hub, "turn", before, text=target + declaration)
        review = view["semantic"]["turns"][-1].get("named_unit_review")
        assert review is not None, original
        assert (review["value"], review["unit"], review["comparison"], review["authority"]) == (
            value, unit, comparison, "NONE",
        )
        assert review["original"]["value"]["source"] == literal
        assert_original_anchor(review["original"]["value"], original)


@pytest.mark.parametrize("original", [
    "南区仓储费用最多第七。", "南区仓储费用最多七到九。", "南区仓储费用最多七左右。",
    "南区仓储费用最多七吗？", "南区仓储费用最多七美元。", "南区仓储费用最多‘七’。",
    "客户表示南区仓储费用最多七。", "假设南区仓储费用最多七。", "南区仓储费用最多七个百分点。",
    "南区仓储费用最多七次。", "南区仓储费用最多且至少七。", "南区仓储费用最多-七。",
    "南区仓储费用最多七月。", "南区仓储费用最多七点。", "南区仓储费用最多。。。七。",
    "南区仓储费用比预算还多七。", "南区仓储费用比原先还多两。", "南区仓储费用比北区的还多七。",
    "南区仓储费用比预算还多7。", "南区仓储费用最多七!?", "南区仓储费用最多七。？",
])
def test_short_scalar_does_not_bypass_existing_scope_and_unit_checks(original):
    hub = ConversationHub()
    view = call(hub, "turn", call(hub, "start", question=original), text="南区仓储费用的币种为加元。")
    assert "named_unit_review" not in view["semantic"]["turns"][-1]


def bound_selection(view):
    review = view["semantic"]["turns"][-1]["named_unit_review"]
    return {"original_anchor_id": review["original"]["anchor"]["id"],
            "original_revision": review["original"]["revision"],
            "declaration_anchor_id": review["declaration"]["anchor"]["id"],
            "declaration_revision": review["declaration"]["revision"]}


def interval_request(view, lower, upper, unit, **fields):
    review = view["semantic"]["turns"][-1]["named_unit_review"]
    return {**bound_selection(view), "confirmed": True, "observation": {"target": review["original"]["target"]["source"],
                "kind": "fact", "lower": lower, "upper": upper, "unit": unit,
                "horizon": review["period"], "source": "本次用户提供的原始观测", **fields}}


@pytest.mark.parametrize(("original", "declaration", "lower", "upper", "unit", "status", "normalized"), [
    ("黄仓的包裹重量最多30。", "黄仓的包裹重量的计量单位为公斤。", "29999.999999", "30000", "gram",
     "CERTAIN_PASS", ["30000", "1"]),
    ("黄仓的包裹重量必须低于30。", "黄仓的包裹重量的计量单位为公斤。", "30000", "30000", "gram",
     "CERTAIN_FAIL", ["30000", "1"]),
    ("蓝厅的单次时长最多十五。", "蓝厅的单次时长的计量单位为秒。", "0.24", "0.26", "minute",
     "POSSIBLE", ["1", "4"]),
    ("园区的运输距离至少120。", "园区的运输距离单位为公里。", "120000", "120000", "meter",
     "CERTAIN_PASS", ["120000", "1"]),
    ("灯架维修费用每月最高二百。", "灯架维修费用的币种是港元。", "199.99", "200.01", "HKD",
     "POSSIBLE", ["200", "1"]),
])
def test_named_bound_uses_shared_exact_interval_without_granting_authority(
        original, declaration, lower, upper, unit, status, normalized):
    hub = ConversationHub()
    view = call(hub, "turn", call(hub, "start", question=original), text=declaration)
    args = interval_request(view, lower, upper, unit)
    result = call(hub, "evaluate_named_unit_bound", view, **args)
    assert result["status"] == status and result["calculation"]["threshold"] == normalized
    assert result["method_id"] == "c028_interval_feasibility"
    assert result["authority"] == "NONE" and result["admission"] == "NOT_ADMITTED"
    assert result["source"] == view["semantic"]["turns"][-1]["named_unit_review"]
    if "必须" in original:
        modal = result["source"]["original"]["modal"]
        assert_original_anchor(modal, original)
        assert modal["source"] == "必须"
    assert call(hub, "evaluate_named_unit_bound", view, **args) == result
    result["source"]["declaration"]["anchor"]["source"] = "改写返回值"
    assert call(hub, "evaluate_named_unit_bound", view, **args)["source"] == view["semantic"]["turns"][-1]["named_unit_review"]
    assert hub._sessions[view["session_id"]].revision == view["revision"]
    assert view["analysis"] is None and not any(c["status"] == "USER_CONFIRMED" for c in view["claims"])


def test_named_bound_does_not_mix_dimensions_scopes_sources_or_superseded_revisions():
    hub = ConversationHub()
    view = call(hub, "turn", call(hub, "start", question="灯架维修费用每月最高二百。"),
                text="灯架维修费用的币种是港元。")
    exact = interval_request(view, "170", "180", "HKD")
    check = "evaluate_named_unit_bound"
    for override in ({"unit": "USD"}, {"unit": "港币"}, {"target": "其它灯架维修费用"},
                     {"horizon": "year"}, {"horizon": None}, {"kind": "estimate"},
                     {"lower": None}, {"source": " "}, {"lower": "-1"}):
        observation = {**exact["observation"], **override}
        result = call(hub, check, view, **{**exact, "observation": observation})
        assert result["status"] == "UNKNOWN" and result["calculation"] is None
    with pytest.raises(ValueError):
        call(hub, check, view, **{**exact, "observation": {**exact["observation"], "upper": 180.0}})
    with pytest.raises(PermissionError):
        call(hub, check, view, **{**exact, "confirmed": False})
    for key in ("original_anchor_id", "declaration_anchor_id", "original_revision", "declaration_revision"):
        with pytest.raises(ValueError):
            call(hub, check, view, **{**exact, key: "0" * 24 if key.endswith("id") else 3})
    later = call(hub, "confirm", view, accept_context=True)
    with pytest.raises(ValueError):
        call(hub, check, later, **exact)
    with pytest.raises(ValueError):
        call(hub, check, view, **exact)


@pytest.mark.parametrize("inconsistency", ["turn_index", "encoding", "generation", "duplicate_revision", "raw_text"])
def test_named_bound_rejects_ambiguous_or_inconsistent_raw_turn_identity(inconsistency):
    hub = ConversationHub()
    initial = call(hub, "start", question="核对一下灯架的使用条件。")
    prior = call(hub, "turn", initial, text="灯架维修费用每月最高二百。")
    view = call(hub, "turn", prior, text="灯架维修费用的币种是港元。")
    request = interval_request(view, "170", "180", "HKD")
    operation = "evaluate_named_unit_bound"
    assert call(hub, operation, view, **request)["status"] == "CERTAIN_PASS"
    row = hub._sessions[view["session_id"]]
    original = row.semantic_turns[-2]["raw_turn"]
    if inconsistency == "turn_index":
        original["turn_index"] += 1
    elif inconsistency == "encoding":
        original["encoding"] = "utf8_bytes"
    elif inconsistency == "generation":
        original["authority_generation"] += 1
    elif inconsistency == "duplicate_revision":
        row.semantic_turns[0]["raw_turn"]["revision"] = original["revision"]
    else:
        row.dialogue[-2]["text"] = "灯架维护费用每月最高二百。"
    with pytest.raises(ValueError):
        call(hub, operation, view, **request)


def test_comparison_replays_two_explicit_bounds_and_preserves_exact_outcome_change():
    hub = ConversationHub()
    origin = call(hub, "start", question="蓝厅的单次时长最多七。")
    old = call(hub, "turn", origin, text="蓝厅的单次时长的计量单位为分钟。")
    update = call(hub, "turn", old, text="蓝厅的单次时长最多三百。")
    view = call(hub, "turn", update, text="蓝厅的单次时长的计量单位为秒。")
    observation = interval_request(view, "361", "361", "second")["observation"]
    request = {"prior": bound_selection(old), "current": bound_selection(view), "observation": observation}
    operation = "compare_named_unit_bounds"
    with pytest.raises(PermissionError):
        call(hub, operation, view, **request)
    result = call(hub, operation, view, **request, confirmed=True)
    assert (result["status"], result["authority"], result["outcome_changed"]) == ("RECOMPUTED", "NONE", True)
    assert result["prior"]["status"] == "CERTAIN_PASS" and result["current"]["status"] == "CERTAIN_FAIL"
    assert result["prior"]["calculation"]["threshold"] == ["7", "1"]
    assert result["current"]["calculation"]["threshold"] == ["5", "1"]
    assert result["current"]["calculation"]["lower"] == ["361", "60"]
    assert result["prior"]["source"]["original"]["revision"] == origin["revision"]
    assert result["current"]["source"]["original"]["revision"] == update["revision"]
    assert not any(item["status"] == "USER_CONFIRMED" for item in view["claims"])
    result["prior"]["source"]["value"] = "700"
    result["current"]["source"]["declaration"]["unit"]["source"] = "手工改写"
    assert call(hub, operation, view, **request, confirmed=True)["prior"]["source"]["value"] == "7"
    assert call(hub, "evaluate_named_unit_bound", view, **interval_request(view, 361, 361, "second"))["status"] == "CERTAIN_FAIL"
    assert call(hub, operation, view, **{**request, "observation": {**observation, "kind": "estimate"}},
                confirmed=True)["outcome_changed"] is None
    with pytest.raises(ValueError):
        call(hub, operation, view, **{**request, "prior": {**request["prior"], "original_anchor_id": "0" * 24}},
             confirmed=True)
    afterwards = call(hub, "turn", view, text="先不使用此项。")
    with pytest.raises(ValueError):
        call(hub, operation, afterwards, **request, confirmed=True)


@pytest.mark.parametrize(("update", "declaration"), [
    ("灯架维修费用每月最高一。", "灯架维修费用的币种为美元。"),
    ("灯架维修费用每年最高一。", "灯架维修费用的币种为港元。"),
    ("灯架维修费用每月必须低于三。", "灯架维修费用的币种为港元。"),
    ("书架维修费用每月最高一。", "书架维修费用的币种为港元。"),
])
def test_comparison_never_converts_currency_period_operator_or_property(update, declaration):
    hub = ConversationHub()
    origin = call(hub, "start", question="灯架维修费用每月最高二。")
    old = call(hub, "turn", origin, text="灯架维修费用的币种为港元。")
    current = call(hub, "turn", old, text=update)
    view = call(hub, "turn", current, text=declaration)
    observation = interval_request(view, 0, 1, "HKD")["observation"]
    with pytest.raises(ValueError):
        call(hub, "compare_named_unit_bounds", view, prior=bound_selection(old), current=bound_selection(view),
             observation=observation, confirmed=True)


@pytest.fixture(scope="module")
def models():
    directory = Path(__file__).resolve().parents[1] / "models"
    names = ("v15_estimate_roles_fusion_zh", "v15_closed_unit_sources_fusion_zh")
    paths = [directory / f"{name}.json" for name in names]
    return [load_candidate(path, sha256(path.read_bytes()).hexdigest()) for path in paths]


@pytest.mark.parametrize("source", [
    "南区仓储费用最多.25，币种为加元。",
    "南区仓储费用最多每平方米五百，币种为加元。",
    "南区仓储费用最多另加五百，币种为加元。",
    "南区仓储费用最多不含税五百，币种为加元。",
])
def test_forged_same_turn_scalar_is_rejected_at_new_candidate_generation_and_validation(models, source):
    old, current = models
    raw = RawTurn(source, "closed-unit-sources", 1, 0, 1)
    previous = old.parse(raw)
    assert any("qualified_quantity" in frame for frame in _ground(source, previous))
    assert all("qualified_quantity" not in frame for frame in current.parse(raw))
    with pytest.raises(ValueError, match="requires its source"):
        _ground(source, previous, closed_scalar=True)


@pytest.mark.parametrize(("source", "expected"), [
    ("南区仓储费用最多0.25，币种为加元。", ("0.25", "CAD", None)),
    ("灯架维修费用每月最多二百，币种为港元。", ("200", "HKD", "month")),
    ("关于水桐岛的备件预留费用，预计是九千，币种为日元。", ("9000", "JPY", None)),
    ("按摩费用最多五百，币种为加元。", ("500", "CAD", None)),
    ("按钮维修费用最多五百，币种为加元。", ("500", "CAD", None)),
    ("工作台每次维护费用最多五百，币种为加元。", ("500", "CAD", "event")),
])
def test_complete_same_turn_scalar_and_period_still_validate(models, source, expected):
    _, current = models
    raw = RawTurn(source, "strict-unit-positive", 1, 0, 1)
    [frame] = _ground(source, current.parse(raw), closed_scalar=True)
    result = frame["qualified_quantity"]
    assert (result["value"], result["unit"], result["period"]) == expected


@pytest.mark.parametrize("source", [
    "每晚南区仓储费用最多五百，币种为加元。",
    "南区仓储费用按年度最多五百，币种为加元。",
    "截至月底前南区仓储费用最多五百，币种为加元。",
    "南区仓储费用最多税前五百，币种为加元。",
    "南区仓储费用未超过五百，币种为加元。",
    "南区仓储费用没有超过五百，币种为加元。",
    "南区仓储费用并非最多五百，币种为加元。",
    "月均南区仓储费用最多五百，币种为加元。",
])
def test_same_turn_rates_and_time_must_have_complete_qualified_sources(models, source):
    _, current = models
    raw = RawTurn(source, "unresolved-unit-scope", 1, 0, 1)
    assert all("qualified_quantity" not in frame for frame in current.parse(raw))
