from psychohistory.decision_parser_registry import ParserRegistry, RawTurn


def test_scoped_hypotheses_preserve_owner_comparison_and_multiple_quantities():
    from psychohistory.decision_structured_language import hypotheses, register_structured

    text = "如果需要夜班，青禾的工资不能低于一万元且墨竹的通勤必须少于四十分钟。"
    frames = hypotheses(text)
    assert [f.parts["metric"]["source"] for f in frames] == ["工资", "通勤"]
    assert [f.parts["subject"]["source"] for f in frames] == ["青禾", "墨竹"]
    assert [f.parts["guard"]["source"] for f in frames] == ["如果需要夜班"] * 2
    registry = ParserRegistry()
    register_structured(registry, None)
    [reply] = registry.propose(RawTurn(text, "test", 1, 0, 0))
    assert reply["authority"] == "NONE"
    assert [c["kind"] for c in reply["candidates"]] == ["lower_inclusive", "upper_strict"]


def test_evidence_status_blocks_reported_and_estimated_thresholds():
    from psychohistory.decision_structured_language import hypotheses

    assert [f.scope for f in hypotheses("朋友说工资至少有一万元。估计开销不会超过八百元。")] == [
        "reported", "estimated",
    ]
    assert [f.cue for f in hypotheses("工资低于一万元就不考虑。工资高于一万元才考虑。")] == [
        "lower_inclusive", "lower_strict",
    ]


def test_number_first_rejection_and_soft_preference_are_distinct():
    from psychohistory.decision_structured_language import hypotheses

    frames = hypotheses("三十分钟及以上的候诊时间都不行。通勤以四十分钟为封顶。我希望休息二十分钟。")
    assert [frame.cue for frame in frames] == ["upper_strict", "upper_inclusive", "preference"]
    assert frames[0].parts["operator"]["source"] == "及以上"


def test_report_and_exception_scope_cross_clause_punctuation():
    from psychohistory.decision_structured_language import hypotheses, register_structured

    text = "朋友说，工资至少一万元。薪资不能低于一万元，除非允许远程。"
    [report, exception] = hypotheses(text)
    assert report.scope == "reported" and report.parts["speaker"]["source"] == "朋友"
    assert exception.scope == "conditional" and exception.parts["guard"]["source"] == "除非允许远程"
    registry = ParserRegistry()
    register_structured(registry, None)
    [result] = registry.propose(RawTurn(text, "test", 1, 0, 0))
    assert [c["kind"] for c in result["candidates"]] == ["none", "lower_inclusive"]


def test_named_comparative_measurement_preserves_quoted_entities():
    from psychohistory.decision_structured_language import hypotheses

    [frame] = hypotheses("「青禾」的「去年工资」高于一万元。")
    assert frame.parts["subject"]["source"] == "青禾"
    assert frame.parts["metric"]["source"] == "去年工资"
    assert frame.cue == "measurement"
