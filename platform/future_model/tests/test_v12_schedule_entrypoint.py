from psychohistory.decision_conversation_api import invoke, operation_schemas


def test_schedule_is_available_through_release_dispatch_with_no_authority():
    assert "joint_schedule" not in operation_schemas(current=True)
    assert "joint_schedule" in operation_schemas(release=True)
    result = invoke(None, "joint_schedule", {
        "confirmed": True, "horizon": 3, "budget": 1, "required_goals": 1, "fixed_slots": [0],
        "tasks": [{"id": "study", "modes": [
            {"id": "class", "release": 0, "deadline": 2,
             "duration": 1, "cost": 1, "goals": 1},
        ]}],
    }, release=True)
    assert result["authority"] == "NONE"
    assert result["status"] == "FEASIBLE"
    assert result["witness"]["placements"][0]["start"] == 1
