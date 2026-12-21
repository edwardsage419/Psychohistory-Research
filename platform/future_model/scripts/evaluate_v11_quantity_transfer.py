"""Replay author quantity families against a checkout and a single-token baseline."""
import argparse
import json
from pathlib import Path
import sys
from time import perf_counter
from statistics import median


GROUPS = {
    "compound": [
        ("甲：步行1小时25分钟", "duration_walk", "85"),
        ("甲：通勤1小时半", "duration_travel", "90"),
        ("甲：排队两个半小时", "duration_wait", "150"),
    ],
    "range": [
        ("甲：步行45分钟到1小时", "duration_walk", "45..60"),
        ("甲：通勤1小时20分钟至2小时", "duration_travel", "80..120"),
        ("甲：准确率九成到百分之九十五", "accuracy", "0.9..0.95"),
    ],
    "transfer": [
        ("甲：运输距离2公里90米", "transport_distance", "2090"),
        ("甲：包裹重量0.75公斤", "parcel_mass", "750"),
        ("甲：包裹质量一千克零五十克", "parcel_mass", "1050"),
    ],
    "scalar_control": [
        ("甲：步行25分钟", "duration_walk", "25"),
        ("甲：通勤1小时", "duration_travel", "60"),
        ("甲：准确率92%", "accuracy", "0.92"),
    ],
    "invalid_control": [
        ("甲：步行-40分钟", "duration_walk", None),
        ("甲：通勤1小时+25分钟", "duration_travel", None),
        ("甲：步行1小时70分钟", "duration_walk", None),
        ("甲：包裹重量5米", "parcel_mass", None),
        ("甲：步行1小时每天", "duration_walk", None),
    ],
}


def single_token(candidates, field):
    """Convert the first explicit typed quantity and ignore its composition."""
    from decimal import Decimal

    factors = {
        "duration": {"minute": Decimal(1), "hour": Decimal(60), "second": Decimal(1) / Decimal(60)},
        "accuracy": {"percent": Decimal("0.01"), "tenth": Decimal("0.1")},
        "transport": {"meter": Decimal(1), "kilometer": Decimal(1000)},
        "parcel": {"gram": Decimal(1), "kilogram": Decimal(1000)},
    }[field.split("_", 1)[0]]
    for item in candidates:
        if (item["kind"] == "quantity" and item["value"] is not None and item["unit"] in factors
                and item["reading"] in {"LITERAL", "DURATION"}):
            return format((Decimal(item["value"]) * factors[item["unit"]]).normalize(), "f")
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    platform = args.checkout / "platform/future_model" if not (args.checkout / "src").is_dir() else args.checkout
    sys.path.insert(0, str(platform / "src"))
    from psychohistory.decision_language import interpret

    results, samples = {}, []
    for group, examples in GROUPS.items():
        native_correct, simple_correct, unexpected_native, unexpected_simple = 0, 0, 0, 0
        for text, field, expected in examples:
            start = perf_counter()
            parsed = interpret(text, compose=True)
            samples.append((perf_counter() - start) * 1000)
            values = [claim["value"] for claim in parsed["claims"] if claim["field"] == field]
            actual = values[0] if len(values) == 1 else None
            simple = single_token(parsed["semantic"]["candidates"], field)
            native_correct += actual == expected and len(values) <= 1
            simple_correct += simple == expected
            unexpected_native += expected is None and bool(values)
            unexpected_simple += expected is None and simple is not None
        results[group] = {"total": len(examples), "native_correct": native_correct, "single_token_correct": simple_correct,
                          "unexpected_native": unexpected_native, "unexpected_single_token": unexpected_simple}
    print(json.dumps({"sample": "author_development", "groups": results,
                      "median_interpret_ms": median(samples)}, indent=2))


if __name__ == "__main__":
    main()
