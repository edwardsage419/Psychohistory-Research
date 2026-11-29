"""Check conditional-policy sensitivity to outer and inner guard qualification."""
import json

from psychohistory.decision_language import interpret
from test_v09_conditional_policy import query, resources, sample

TEXT = "如果下雨，若车站开放，步行最多十五分钟。"
WORLD_BITS = {"tt": (True, True), "tf": (True, False), "ft": (False, True), "ff": (False, False)}


def policy(active, exhaustive=True):
    worlds = [
        {"id": key, "observation": "unknown", "required": ["a" if all(bits) else "b"]}
        for key, bits in WORLD_BITS.items()
        if all(bits[guard] == value for guard, value in active)
    ]
    data = sample(worlds=worlds, exhaustive=exhaustive)
    data["actions"] = [action for action in data["actions"] if action["id"] != "both"]
    result = query(data, resources(4))
    assert result["authority"] == "NONE" and result["admission"] == "NOT_ADMITTED"
    return {"worlds": [row["id"] for row in worlds], "status": result["status"],
            "frontier_points": len(result["frontier"])}


def main():
    semantic = interpret(TEXT, compose=True)["semantic"]
    [observed] = semantic["nested_guard_candidates"]
    assert observed["authority"] == "NONE"
    cases = (
        ("description_only", (), True, "NO_GUARANTEED_POLICY"),
        ("both_verified_true", ((0, True), (1, True)), True, "CONDITIONAL_FEASIBLE"),
        ("outer_missing", ((1, True),), True, "NO_GUARANTEED_POLICY"),
        ("outer_withdrawn", ((1, True),), True, "NO_GUARANTEED_POLICY"),
        ("inner_missing", ((0, True),), True, "NO_GUARANTEED_POLICY"),
        ("outer_false", ((0, False), (1, True)), True, "CONDITIONAL_FEASIBLE"),
        ("contradiction", ((0, True), (0, False), (1, True)), True, "CONFLICT"),
        ("incomplete_domain", ((0, True), (1, True)), False, "UNKNOWN_COVERAGE"),
    )
    receipts = {}
    for name, verified, exhaustive, expected in cases:
        receipts[name] = policy(verified, exhaustive)
        assert receipts[name]["status"] == expected, name
    print(json.dumps({"observed_guard_sources": [observed[key]["source"] for key in ("outer", "inner")],
                      "policy_cases": receipts}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
