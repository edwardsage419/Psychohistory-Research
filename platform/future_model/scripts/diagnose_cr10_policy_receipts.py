"""Check native receipt identity when a policy scope is narrowed, widened, and restored."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import call, create_conversation_root
from test_v09_conditional_policy import sample, today_resources


def run(root):
    hub = create_conversation_root(root)
    view = call(hub, "start", question="如果下雨，若车站开放，步行最多十五分钟。")
    snapshot = today_resources()
    view = call(hub, "update_resources", view, confirmed=True, resources=snapshot)
    request = sample(first_date=snapshot["as_of"], second_date=snapshot["capacity"][1]["date"])
    request["actions"] = [row for row in request["actions"] if row["id"] != "both"]
    narrowed = {**request, "worlds": request["worlds"][:1]}

    def evaluate(state, data):
        result = call(hub, "conditional_policy", state, request=data)
        assert result["authority"] == result["analysis"]["authority"] == "NONE"
        assert result["revision"] == result["analysis"]["scope"]["revision"] == state["revision"]
        return result

    first = evaluate(view, narrowed)
    widened_view = call(hub, "turn", view, text="外层条件尚未核对。")
    widened = evaluate(widened_view, request)
    restored_view = call(hub, "turn", widened_view, text="现在重新核对范围。")
    restored = evaluate(restored_view, narrowed)
    assert first["analysis"]["status"] == restored["analysis"]["status"] == "CONDITIONAL_FEASIBLE"
    assert widened["analysis"]["status"] == "NO_GUARANTEED_POLICY"
    assert first["analysis"]["frontier"] == restored["analysis"]["frontier"]
    for key in ("evidence_epoch", "domain_version", "worlds"):
        assert first["analysis"]["scope"][key] == restored["analysis"]["scope"][key]
    assert first["dependency_sha256"] != restored["dependency_sha256"]
    assert first["analysis"]["dependency_sha256"] != restored["analysis"]["dependency_sha256"]

    rejected = 0
    for past in (view, widened_view):
        try:
            evaluate(past, narrowed)
        except ValueError as error:
            assert "已更新" in str(error)
            rejected += 1
    assert rejected == 2
    return {"statuses": [item["analysis"]["status"] for item in (first, widened, restored)],
            "same_frontier_after_restore": True, "scope_evidence_and_domain_equal": True,
            "new_inner_and_outer_receipt": True, "old_requests_rejected": rejected}


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        print(json.dumps(run(Path(directory)), indent=2))
