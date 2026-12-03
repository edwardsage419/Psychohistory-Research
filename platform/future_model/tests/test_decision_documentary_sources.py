from pathlib import Path

import pytest

from psychohistory.decision_conversation import ConversationHub
from psychohistory.decision_parser_registry import RawTurn, _ground
from psychohistory.decision_structured_language import load_candidate


MODELS = Path(__file__).resolve().parents[1] / "models"
MANIFEST = "v15_documentary_source_fusion_zh.json"
BASELINE = "v15_preference_constituents_fusion_zh.json"
BASELINE_SHA256 = "5ca2806ba903a683dbf04a58fd6d9cf8f2d3cc1e68e22348709f8a9d236ae695"


@pytest.fixture(scope="module")
def models():
    from hashlib import sha256

    path = MODELS / MANIFEST
    return (load_candidate(MODELS / BASELINE, BASELINE_SHA256),
            load_candidate(path, sha256(path.read_bytes()).hexdigest()))


def parse(model, text):
    return _ground(text, model.parse(RawTurn(text, "documentary-source", 1, 0, 1)), closed_scalar=True)


@pytest.mark.parametrize(("text", "document", "subject", "metric", "operator", "quantity", "reading"), [
    ("依据计量台账，云浦桥的净重实测为七公斤。", "计量台账", "云浦桥", "净重", "实测为", "七公斤", "direct"),
    ("根据交接记录，展柜的搬运时长正好十分钟。", "交接记录", "展柜", "搬运时长", "正好", "十分钟", "direct"),
    ("从计时记录看，北线轮渡的用时恰好九分钟。", "计时记录", "北线轮渡", "用时", "恰好", "九分钟", "direct"),
    ("参照盘点清单，青禾库的入库次数为十八次。", "盘点清单", "青禾库", "入库次数", "为", "十八次", "direct"),
    ("据对账报告，维修项目的结算费用为两百美元。", "对账报告", "维修项目", "结算费用", "为", "两百美元", "direct"),
    ("依照监测日志，东线堤坝的高度恰为三米。", "监测日志", "东线堤坝", "高度", "恰为", "三米", "direct"),
    ("按复核记录，乙线的巡查时长约为九分钟。", "复核记录", "乙线", "巡查时长", "约为", "九分钟", "estimated"),
    ("查验验收回执可见，松桥液罐的容积大约为八升。", "验收回执", "松桥液罐", "容积", "大约为", "八升", "estimated"),
    ("根据工位日志：维修台的开门时长确为八分钟。", "工位日志", "维修台", "开门时长", "确为", "八分钟", "direct"),
])
def test_document_and_measured_roles_compose_without_speaker(models, text, document, subject, metric, operator,
                                                              quantity, reading):
    prior, candidate = models
    [row] = parse(candidate, text)
    assert all("source_document" not in item["parts"] for item in parse(prior, text))
    assert (row["kind"], row["reading"]) == (("measurement" if reading == "direct" else "none"), reading)
    assert [row["parts"][key]["source"] for key in ("source_document", "subject", "metric", "operator", "quantity")] == [
        document, subject, metric, operator, quantity,
    ]
    assert "speaker" not in row["parts"]


@pytest.mark.parametrize("text", [
    "按日志，冷藏柜的开门时长恰好八分钟吗？",
    "依据航行日志，邻港船的开门时长恰好八分钟，停泊时间恰好十分钟。",
    "据经理说明，冷藏柜的开门时长恰好八分钟。",
    "按模拟日志，冷藏柜的开门时长恰好八分钟。",
    "按未核实日志，冷藏柜的开门时长为八分钟。",
    "按虚构日志，冷藏柜的开门时长为八分钟。",
    "按草稿记录，冷藏柜的开门时长为八分钟。",
    "按预计报告，冷藏柜的开门时长为八分钟。",
    "依据预计的验收报告，冷藏柜的开门时长恰好八分钟。",
    "参照预算清单，维修台的结算费用为八百元。",
    "按验收记录，冷藏柜的开门时长未必是八分钟。",
    "根据日志，假设冷藏柜的开门时长恰好八分钟。",
    "据检验记录，冷藏柜的开门时长恰好八分钟，如果当天停电。",
    "根据听说的记录，冷藏柜的开门时长恰好八分钟。",
    "按日志和手册，冷藏柜的开门时长恰好八分钟。",
    "据设备日志，冷藏柜的开门时长为八秒每次。",
    "依据实测记录，甲柜和乙柜的开门时长恰好八分钟。",
    "按运行日志，技师说冷藏柜的开门时长恰好八分钟。",
    "依据监测报告，冷藏柜的开门时长应为八分钟。",
    "据验收记录，不认可冷藏柜的开门时长为八分钟。",
    "据验收记录，仅作比较冷藏柜的开门时长为八分钟。",
    "据验收记录，虚构的开门时长为八分钟。",
])
def test_ambiguous_source_and_nonobservations_keep_prior_reading(models, text):
    assert parse(models[0], text) == parse(models[1], text)


@pytest.mark.parametrize("text", [
    "按日志，冷藏柜的开门时长不得超过八分钟。",
    "依据验收报告，冷藏柜的耗时最多八分钟。",
    "参照对账台账，冷藏柜的成本不应超过八百元。",
])
def test_documentary_limit_is_attributed_without_personal_duty(models, text):
    [row] = parse(models[1], text)
    assert (row["kind"], row["reading"]) == ("none", "reported")
    assert "source_document" in row["parts"] and "speaker" not in row["parts"]


@pytest.mark.parametrize(("header", "document"), [
    ("参照对账台账", "对账台账"),
    ("根据盘点清单", "盘点清单"),
    ("查阅完工记录可见", "完工记录"),
    ("依据预算清单", "预算清单"),
    ("依据供应商的台账", "供应商的台账"),
    ("按检验日志及复核记录", "检验日志及复核记录"),
])
def test_shared_host_separates_document_thresholds_from_user_adoption(header, document):
    hub = ConversationHub()
    content = "费用最多八百元"
    view = hub.start(f"{header}，{content}，而且每周不能超过8小时。", release=True)
    assert not view["claims"] and view["analysis"] is None
    turn = view["semantic"]["turns"][-1]
    assert [(edge["actor"]["source"], edge["target"]["source"]) for edge in turn["relations"]
            if edge.get("scope") == "DOCUMENTARY_BASIS"] == [
        (document, content), (document, "而且每周不能超过8小时"),
    ]
    assert not any(item["hard"] for item in turn["obligations"])

    def follow(text):
        return hub.turn(view["session_id"], view["revision"], text, session_instance=view["session_instance"])

    agreed = follow("对。")
    assert agreed["analysis"] is None and not agreed["claims"]
    view = agreed
    adopted = follow(f"{header}，{content}，但我本人要求费用不能超过六百元。")
    [personal] = [cl for cl in adopted["claims"] if cl["field"] == "cost_max"]
    assert personal["value"] == "600" and personal["status"] == "PROVISIONAL"


@pytest.mark.parametrize(("content", "adopted"), [
    ("我确认文件上写着费用不能超过八百元", False),
    ("但我只是引用费用不能超过八百元", False),
    ("但我还没采用费用不能超过八百元", False),
    ("我的费用不能超过八百元", False),
    ("我要求核实文件是否写着费用不能超过八百元", False),
    ("我明确采用费用不能超过八百元", True),
    ("我本人采纳费用不能超过八百元", True),
])
def test_document_scope_ends_only_after_a_supported_own_declaration(content, adopted):
    state = ConversationHub().start(f"根据盘点清单，{content}。", release=True)
    assert bool([item for item in state["claims"] if item["field"] == "cost_max"]) is adopted
    assert state["analysis"] is None


def test_document_colon_and_later_source_keep_distinct_anchors_and_no_ledger_claims():
    text = "根据盘点清单：费用最多八百元，另据校对日志，每周不能超过8小时。"
    state = ConversationHub().start(text, release=True)
    assert not state["claims"]
    [turn] = state["semantic"]["turns"]
    assert [(item["actor"]["source"], item["target"]["source"]) for item in turn["relations"]
            if item.get("scope") == "DOCUMENTARY_BASIS"] == [
        ("盘点清单", "费用最多八百元"), ("校对日志", "每周不能超过8小时"),
    ]


def test_documentary_citation_and_explicit_speech_are_independent_sources():
    state = ConversationHub().start("据验收记录，经理说冷藏柜的维修费用最多八百元。", release=True)
    assert not state["claims"]
    [turn] = state["semantic"]["turns"]
    assert [(item.get("scope"), item["actor"]["source"]) for item in turn["relations"]
            if item["kind"] == "attribution"] == [("DOCUMENTARY_BASIS", "验收记录"), ("REPORTED_COMPLEMENT", "经理")]


@pytest.mark.parametrize("qualifier", [
    "但我仅复述", "但我不是在采用", "我决定暂不采纳这一条", "我希望不要把它当作我的要求",
    "我要求不要套用", "我接受其为外部规定", "经理说，我要求费用不能超过八百元",
])
def test_first_person_qualification_does_not_release_following_document_statement(qualifier):
    state = ConversationHub().start(f"根据盘点清单，费用最多八百元，{qualifier}，费用最多六百元。", release=True)
    assert not state["claims"]
