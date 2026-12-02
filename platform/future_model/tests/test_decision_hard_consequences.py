import pytest

from psychohistory.decision_conversation import ConversationHub
from psychohistory.decision_conversation_api import invoke
from psychohistory.decision_language import interpret


@pytest.mark.parametrize(("text", "event", "effect"), [
    ("延期会失去报名资格。", "延期", "失去报名资格"),
    ("逾期提交就失去参赛资格。", "逾期提交", "失去参赛资格"),
    ("如果我晚交，就会被取消投标资格。", "晚交", "被取消投标资格"),
    ("超过截止时间，申请自动作废。", "超过截止时间", "申请自动作废"),
    ("迟交将失去申请资格。", "迟交", "失去申请资格"),
    ("一旦错过报名截止，参赛资格就作废。", "错过报名截止", "参赛资格就作废"),
    ("以下是别队的规则。回到我自己的投标。要是我晚交，就会被取消投标资格。", "晚交", "被取消投标资格"),
    ("延期会失去报名资格。下月的聚会取消，与我的计划无关。", "延期", "失去报名资格"),
    ("延期会失去报名资格。现在谈他们的预算。", "延期", "失去报名资格"),
])
def test_condition_and_eligibility_loss_remain_separate_source_roles(text, event, effect):
    result = interpret(text, compose=True)
    [reading] = result["semantic"]["hard_consequences"]
    assert reading["type"] == "eligibility_loss" and reading["authority"] == "NONE"
    assert (reading["trigger"]["source"], reading["effect"]["source"]) == (event, effect)
    for anchor in (reading["trigger"], reading["effect"], reading["source"]):
        assert text[anchor["span"]["start"]:anchor["span"]["end"]] == anchor["source"]
    assert not result["claims"]
    [obligation] = [item for item in result["semantic"]["obligations"] if item["field"] == "eligibility_loss"]
    assert obligation["hard"] and obligation["status"] == "UNKNOWN" and obligation["condition"] == event


@pytest.mark.parametrize(("text", "funding", "event", "effect"), [
    ("预算要靠这笔奖金，不发就撑不住。", "这笔奖金", "不发", "撑不住"),
    ("预付款要靠这笔补助，如果没到账就付不起。", "这笔补助", "没到账", "付不起"),
    ("房租全靠这笔补贴，若不到账就交不起。", "这笔补贴", "不到账", "交不起"),
    ("首期款要靠这笔回款。没有到账就无法付款。", "这笔回款", "没有到账", "无法付款"),
    ("押金依赖这笔津贴，不发放就付不起。", "这笔津贴", "不发放", "付不起"),
    ("学费取决于这笔报销款。要是收不到，就无法按时付款。", "这笔报销款", "收不到", "无法按时付款"),
])
def test_financial_shortfall_needs_an_explicit_dependency(text, funding, event, effect):
    result = interpret(text, compose=True)
    [reading] = result["semantic"]["hard_consequences"]
    assert reading["type"] == "funding_shortfall" and reading["authority"] == "NONE"
    assert (reading["resource"]["source"], reading["trigger"]["source"], reading["effect"]["source"]) == (
        funding, event, effect,
    )
    assert reading["basis"]["span"]["end"] < reading["trigger"]["span"]["start"]
    assert not result["claims"]


@pytest.mark.parametrize("text", [
    "逾期提交会失去参赛资格吗？",
    "延期会失去报名资格！？",
    "晚交也不会取消申请资格。",
    "如果晚交，也许会被取消投标资格。",
    "如果政策改变，延期会失去报名资格。",
    "假使比赛继续办，错过截止时间就失去参赛资格。",
    "假如明年仍办比赛。逾期提交就失去参赛资格。",
    "财务说，晚交就失去投标资格。",
    "校方通知，晚交就失去参赛资格。",
    "晚交就失去参赛资格。这只是示例。",
    "晚交就失去参赛资格。上面这句话是参考稿。",
    "这里只是做个假设。延期会失去报名资格。",
    "这是会计的例子。延期会失去报名资格。",
    "只对线上报名，延期会失去报名资格。",
    "以下仅是别队的规则。错过截止时间就失去参赛资格。",
    "晚交就失去投标资格。朋友这么提醒别人的，与我的计划无关。",
    "「逾期提交就失去参赛资格。」",
    "逾期提交或更改地址就失去参赛资格。",
    "参赛资格作废。延期的通知还没收到。",
    "不发就撑不住。",
    "预算可能要靠这笔奖金，不发就撑不住。",
    "预算要靠这笔奖金，不发也撑得住。",
    "这笔奖金不发就撑不住？",
    "房租全靠这笔补贴，尾款不发就付不起。",
    "预算要靠这笔奖金。物业说，没到账就付不起。",
    "说的是室友的房租。房租全靠这笔补贴。没到账就交不起。",
    "预算要靠这笔奖金。没到账就付不起。其实说的是他们的预算。",
    "预算要靠这笔奖金，不发就撑不住。补充一下，这些是算术练习。",
])
def test_questions_hypotheticals_attribution_and_unbound_resources_abstain(text):
    result = interpret(text, compose=True)
    assert not result["semantic"].get("hard_consequences")
    assert not any(item["field"] in {"eligibility_loss", "funding_shortfall"}
                   for item in result["semantic"]["obligations"])


@pytest.mark.parametrize(("question", "update", "category"), [
    ("我大概五天能写完。以前这种活拖了十来天也有。下周五必须交，提前做完没奖。",
     "还剩七个实际工作日，延期会失去报名资格。", "eligibility_loss"),
    ("同事说这家公司奖金一般两万，HR邮件只写底薪。预算要靠这笔奖金，不发就撑不住。",
     "合同没有保证，发放时间也不清楚。", "funding_shortfall"),
])
def test_release_keeps_the_consequence_and_no_unverified_parameters(question, update, category):
    hub = ConversationHub()
    start = invoke(hub, "start", {"question": question}, release=True)
    keys = ("session_id", "session_instance", "revision")
    changed = invoke(hub, "turn", {**{key: start[key] for key in keys}, "text": update}, release=True)
    assert changed["analysis"] is None
    recorded = [item for turn in changed["semantic"]["turns"] for item in turn.get("hard_consequences", ())]
    assert [item["type"] for item in recorded] == [category]
    acknowledged = invoke(hub, "confirm", {**{key: changed[key] for key in keys}, "accept_context": True}, release=True)
    assert acknowledged["analysis"] is None and not acknowledged["state"]["constraints"]
    assert any(item["field"] == category for item in acknowledged["semantic"]["blocking_obligations"])


@pytest.mark.parametrize(("source", "category"), [
    ("延期会失去报名资格", "eligibility_loss"),
    ("预算要靠这笔奖金。没到账就付不起", "funding_shortfall"),
])
def test_exact_next_turn_attribution_releases_only_the_original_reported_consequence(source, category):
    hub = ConversationHub()

    def request(op, view=None, **body):
        if view is not None:
            body.update({key: view[key] for key in ("session_id", "session_instance", "revision")})
        return invoke(hub, op, body, release=True)

    question = (
        "我想在「方案甲」和「方案乙」之间选一个。方案甲费用200元。方案乙费用300元。预算不能超过250元。"
    )

    def begin():
        original = request("start", question=question)
        checked = request("confirm", original, accept_context=True, claim_ids=[item["id"] for item in original["claims"]],
                          option_ids=[item["id"] for item in original["options"]])
        return request("turn", checked, text=source + "。")

    pending = begin()
    assert any(item["field"] == category for item in pending["semantic"]["blocking_obligations"])
    unrelated = request("turn", pending, text="上一条「同一个来源」只是同事的例子，不是我的义务。")
    assert any(item["field"] == category for item in unrelated["semantic"]["blocking_obligations"])

    pending = begin()
    attributed = request("turn", pending, text=f"上一条「{source}」只是同事的例子，不是我的义务。")
    resumed = request("confirm", attributed, accept_context=True)
    proof = resumed["semantic"]["turns"][-1]["consequence_attribution"]
    assert proof["previous"]["anchor"]["source"] == source and proof["previous"]["revision"] == pending["revision"]
    assert proof["authority"] == "NONE"
    assert not resumed["semantic"]["blocking_obligations"]
    assert [item["status"] for item in resumed["analysis"]["feasibility"]] == ["ACCEPT", "REJECT"]
    assert [item["threshold"] for item in resumed["state"]["constraints"]] == ["250"]


def test_consequence_attribution_keeps_a_separate_obligation_from_the_same_turn():
    original = "逾期提交就失去参赛资格。延期会失去投标资格。"
    correction = "上一条「延期会失去投标资格」只是同事的例子，不是我的义务。"
    hub = ConversationHub()
    first = invoke(hub, "start", {"question": original}, release=True)
    keys = ("session_id", "session_instance", "revision")
    after = invoke(hub, "turn", {**{key: first[key] for key in keys}, "text": correction}, release=True)
    remaining = [item["source"] for item in after["semantic"]["blocking_obligations"] if item["field"] == "eligibility_loss"]
    assert remaining == ["逾期提交就失去参赛资格"]
