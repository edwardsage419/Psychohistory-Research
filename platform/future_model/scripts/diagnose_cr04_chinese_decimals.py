"""Compare qualified evidence with unguarded readings of Chinese fractional quantities."""

from decimal import Decimal
import json

from psychohistory.decision_language import _number, _qualified_number, interpret, is_projectable_quantity


SCALARS = {
    "十二点五": "12.5", "十二点五六": "12.56", "十点〇五": "10.05", "一百零二点五": "102.5",
    "二十点九": "20.9", "五点五": "5.5", "一点零五": "1.05", "１２．５": "12.5", "壹拾贰点伍": "12.5",
    "十二点五万": "125000", "三点五万": "35000", "12.50": "12.5", "12.5万": "125000",
    "十万零一十二点五": "100012.5", "十二点5": "12.5", "十三点八零": "13.8",
}
UNRESOLVED = (
    "一百二点五", "一万二点五", "五六点七", "一二点三", "十十点五", "十二点半", "十二点",
    "12.5.6", "12点5点6", "负十二点五", "百分之十二点五", "12e3.5", "十二点五 6",
    "一亿点九亿", "0.000000001", "一千亿点五亿",
    "十二点点五", "十二点五点", "十二点五．", "零十点五", "一百零十点五", "三万点五万", "十二点两", "十二点俩",
    "二零十点五", "一亿万点五", "十２３点五",
)
CONTEXTS = {
    "walk_bound": "🧭。步行时间最多十二点五分钟。",
    "wait_bound": "等待时间最多十二点五六分钟。",
    "fixed_clock_with_walk_bound": "下午十二点五分开会。步行最多十二点五分钟。",
    "grouped_clock": "最晚十二点半之前出门。",
    "money_with_position": "预算最多一百零二点五元。",
    "scaled_budget": "预算最多十二点五万元。",
    "ambiguous_walk": "步行时间最多一百二点五分钟。",
    "ambiguous_budget": "预算最多五六点七元。",
    "ambiguous_period": "借用期一百二点五天内归还。",
    "signed_bound": "步行时间最多负十二点五分钟。",
    "repeated_han_point": "步行时间最多十二点五点六分钟。",
    "repeated_mixed_point": "预算最多十二点五．六元。",
    "trailing_point": "预算最多十二点五．元。",
    "separated_currency": "预算最多十二点五另计元。",
    "minutes_in_budget": "预算最多十二点五分钟。",
    "malformed_clock_minute": "上午九点十二点零分开会。",
    "full_width": "步行时间最多１２．５分钟。",
    "range": "甲：步行十二点五至十三点五分钟。",
    "guard_and_independent_budget": "如果下雨，步行时间最多十二点五分钟。预算最多四百元。",
    "estimate": "朋友说步行大约十二点五分钟。",
}


def reading(token, expected):
    raw = _number(token)
    unguarded = raw if raw is not None and is_projectable_quantity(Decimal(raw)) else None
    return {"token": token, "expected": expected, "unguarded": unguarded, "qualified": _qualified_number(token)}


def context(text):
    result = interpret(text, compose=True)
    semantic = result["semantic"]
    return {
        "claims": [[item[key] for key in ("field", "value", "unit", "kind", "source")] for item in result["claims"]],
        "clocks": [item for item in semantic["candidates"] if item["kind"] == "clock"],
        "frames": [{key: frame[key] for key in ("source", "epistemic", "guard", "quantity_expression") if key in frame}
                   for frame in semantic["frames"]],
        "obligations": [[item[key] for key in ("source", "condition", "hard", "reason") if key in item]
                        for item in semantic["obligations"]],
    }


def main():
    rows = [reading(token, value) for token, value in SCALARS.items()]
    rows.extend(reading(token, None) for token in UNRESOLVED)
    score = {
        mode: {"matched": sum(row[mode] == row["expected"] for row in rows if row["expected"] is not None),
               "false_acceptances": [row["token"] for row in rows if row["expected"] is None and row[mode] is not None]}
        for mode in ("unguarded", "qualified")
    }
    print(json.dumps({"scalars": rows, "summary": score, "contexts": {key: context(value) for key, value in CONTEXTS.items()}},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
