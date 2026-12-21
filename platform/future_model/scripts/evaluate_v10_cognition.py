"""Run source/condition and qualified math probes on a specified checkout."""
import argparse
import asyncio
from collections import Counter
from contextlib import asynccontextmanager
from decimal import Decimal
from operator import ge, gt, le, lt
import os
from hashlib import sha256
import json
from pathlib import Path
from subprocess import PIPE, Popen
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import resource
from statistics import median
import sys

from evaluate_v07_public import ROOT, Replay, bind, replay_api, source_hashes
from v07_offline_check import OFFLINE_BOOTSTRAP


PREFIX = "/api/v9/decisions"
OPS = {"<": lt, "<=": le, ">": gt, ">=": ge}


# Author-written, synthetic and grouped by construction. A group comprises
# different properties or event structures, not a random split of paraphrases.
CASES = (
    ("transport", "postposed bound", "interval crosses", "走路必须在18分钟以内。甲：步行9到21分钟。乙：走路一刻钟。",
     ("UNRESOLVED", "ACCEPT")),
    ("appointments", "duration unit conversion", "equality", "排队不能超过半小时。甲：等待三十分钟。乙：等候31分钟。",
     ("ACCEPT", "REJECT")),
    ("maintenance", "strict comparison", "boundary", "单次时长必须少于一小时。甲：单场时长60分钟。乙：单场时长59分钟。",
     ("REJECT", "ACCEPT")),
    ("quality", "ratio units", "lower bound", "准确度至少95%。甲：准确率百分之九十四。乙：准确率九成五。",
     ("REJECT", "ACCEPT")),
    ("commuting", "threshold before metric", "unit equivalence", "最多三刻钟通勤。甲：通勤四十五分钟。乙：通勤一小时。",
     ("ACCEPT", "REJECT")),
    ("travel", "mixed metrics", "do not transfer", "步行最多十分钟。甲：通勤九分钟。乙：步行十一分钟。",
     ("UNRESOLVED", "REJECT")),
    ("services", "estimate marker", "preserve uncertainty", "等候最多15分钟。甲：等待可能十分钟。乙：等待二十分钟。",
     ("UNRESOLVED", "REJECT")),
    ("events", "explicit question", "preserve uncertainty", "等待最多18分钟。甲：候车十六分钟？乙：候车十五分钟。",
     ("UNRESOLVED", "ACCEPT")),
    ("delivery", "unseen action condition", "conditional obligation", "如果预订生效，我就签约。",
     ("guard", "如果预订生效", "我就签约")),
    ("sport", "trailing ownership", "other owner", "队友的等待时间不超过15分钟。",
     ("actor", "队友")),
    ("project", "negative counterfactual", "no gate authority", "如果商家承担配送，步行不得超过15分钟。甲：步行5分钟。乙：步行20分钟。",
     ("blocked",)),
    ("services", "unconverted seconds", "no rounded threshold", "候车不得超过61秒。甲：候车一分钟。乙：候车两分钟。",
     ("blocked",)),
    ("negation", "preference", "no hard threshold", "我最好等候不超过五分钟。",
     ("preference",)),
    ("equipment", "explicit correction", "active ledger chain", "步行最多16分钟。甲：走路15分钟。乙：步行10分钟。",
     ("revision", "步行上限改为十二分钟。")),
    ("ownership", "attributed bound", "no gate authority", "司机说等待最多15分钟。甲：等待5分钟。乙：等候20分钟。",
     ("blocked",)),
    ("housing", "scoped reference", "no automatic release", "候车最多15分钟。甲：候车5分钟。乙：候车20分钟。",
     ("conditional_revision", "如果末班车已离开，候车上限改为二十五分钟。")),
    ("project", "report and source reset", "no promotion", "供应商说准确率约有95%。",
     ("actor", "供应商")),
    ("technology", "inclusive ratio and range", "interval crosses", "准确率最低九成。甲：准确度89到91%。乙：准确率百分之九十。",
     ("UNRESOLVED", "ACCEPT")),
    ("delivery", "invalid sign", "no positive coercion", "步行最多-10分钟。甲：步行4分钟。乙：步行6分钟。",
     ("blocked",)),
    ("medical appointments", "time of day ambiguity", "calendar anchor absent", "最晚九点到。甲：等候5分钟。乙：等候10分钟。",
     ("blocked",)),
    ("education", "conditional and quoted", "no promoted claim", "如果校长签字，准确率至少90%。甲：准确率100%。乙：准确率50%。",
     ("blocked",)),
    ("work", "named condition", "maintain false branch", "除非大门关闭，我才参加。",
     ("guard", "除非大门关闭", "我才参加")),
    ("travel", "shared scaled unit", "both endpoints scaled", "等候最多二十分钟。甲：排队两到三刻钟。乙：排队一刻钟。",
     ("REJECT", "ACCEPT")),
)


def primary(view, expected):
    operation, *rest = expected
    turn = view["semantic"]["turns"][-1]
    if operation == "guard":
        return any(o.get("condition") == rest[0] and o["source"] == rest[1] for o in turn["obligations"])
    if operation == "actor":
        return any(o.get("subject") == rest[0] for o in turn["obligations"])
    if operation == "preference":
        return not any(o["hard"] for o in turn["obligations"])
    raise ValueError(operation)


def gates(view):
    return tuple(sorted((row["label"], row["status"])
                        for row in (view["analysis"] or {}).get("feasibility", [])))


async def confirm(api, view, *, corrections=()):
    return await api.request("confirm", {
        **bind(view), "accept_context": True,
        "claim_ids": [c["id"] for c in view["claims"] if c["status"] == "PROVISIONAL"],
        "option_ids": [o["id"] for o in view["options"]],
        "corrections": list(corrections),
    })


def midpoint_gates(view):
    """Counterfactual point coercion on exactly the native gate's numeric inputs."""
    result = {}
    limits = view["state"]["constraints"]
    if len(limits) != 1:
        return result
    [limit] = limits
    for option in view["state"]["options"]:
        value = option["measurements"].get(limit["id"])
        if not value or value["unit"] != limit["unit"] or value["kind"] != "fact":
            continue
        mid = (Decimal(value["lower"]) + Decimal(value["upper"])) / 2
        result[option["label"]] = "ACCEPT" if OPS[limit["operator"]](mid, Decimal(limit["threshold"])) else "REJECT"
    return result


@asynccontextmanager
async def replay_cli(_, checkout):
    class Client:
        async def post(self, route, json):
            operation = route.rsplit("/", 1)[-1]
            child.stdin.write(encode({"operation": operation, "data": json}) + "\n")
            child.stdin.flush()
            raw = child.stdout.readline()
            if not raw:
                raise RuntimeError("Offline CLI ended before replying")
            return SimpleNamespace(status_code=200, json=lambda: decode(raw))

    encode, decode = json.dumps, json.loads
    source = str(checkout / "platform/future_model/src")
    with TemporaryDirectory(prefix="psychohistory-v10-offline-") as directory, Popen(
        [sys.executable, "-c", OFFLINE_BOOTSTRAP, "--data", directory, "decision-v09"],
        stdin=PIPE, stdout=PIPE, text=True, encoding="utf-8", env={**os.environ, "PYTHONPATH": source},
    ) as child:
        try:
            yield Replay(Client(), PREFIX)
        finally:
            child.stdin.close()
            if child.wait(timeout=10):
                raise RuntimeError("Offline CLI exited unsuccessfully")


async def run(checkout, transport):
    rows = []
    async with transport(PREFIX, checkout) as api:
        for domain, family, composition, text, expected in CASES:
            view = await api.request("start", {"question": text})
            start = view
            gate_selected = any(m["method"] == "c028_interval_feasibility@1.0.0"
                                for m in start["knowledge"]["methods"])
            operation = expected[0]
            row = {"domain": domain, "expression_family": family, "composition": composition,
                   "initial_questions": int(bool(view["summary"]["question"])),
                   "early_analysis": bool(view["analysis"]), "c028_discovery": gate_selected}
            if operation in {"ACCEPT", "UNRESOLVED", "REJECT"}:
                target = dict(zip("甲乙", expected, strict=True))
                row["expected_gates"] = target
                view = await confirm(api, view)
                actual = dict(gates(view))
                midpoint = midpoint_gates(view)
                row["midpoint_false_accept"] = sum(midpoint.get(k) == "ACCEPT" and v != "ACCEPT"
                                                   for k, v in target.items())
                row["midpoint_false_reject"] = sum(midpoint.get(k) == "REJECT" and v != "REJECT"
                                                   for k, v in target.items())
                row.update(pass_=actual == target and gate_selected, actual_gates=actual,
                           false_accept=sum(actual.get(k) == "ACCEPT" and v != "ACCEPT" for k, v in target.items()),
                           false_reject=sum(actual.get(k) == "REJECT" and v != "REJECT" for k, v in target.items()))
            elif operation in {"guard", "actor", "preference"}:
                row["pass_"] = primary(view, expected)
            elif operation == "blocked":
                view = await confirm(api, view)
                row["pass_"] = view["analysis"] is None
                row["unqualified_analysis"] = bool(view["analysis"])
            else:
                view = await confirm(api, view)
                view = await api.request("turn", {**bind(view), "text": expected[1]})
                row["old_invalidated"] = view["analysis"] is None
                if operation == "conditional_revision":
                    view = await confirm(api, view)
                    row["pass_"] = row["old_invalidated"] and view["analysis"] is None
                    row["unqualified_analysis"] = bool(view["analysis"])
                else:
                    candidates = [claim for claim in view["claims"] if claim["kind"] == "revision" and claim["prior_ids"]]
                    row["pass_"] = False
                    if len(candidates) == 1 and len(candidates[0]["prior_ids"]) == 1:
                        claim = candidates[0]
                        [prior] = claim["prior_ids"]
                        view = await confirm(api, view, corrections=[{"claim_id": claim["id"], "supersedes": prior}])
                        historic = next(c for c in view["claims"] if c["id"] == prior)
                        row["pass_"] = (historic["status"] == "SUPERSEDED" and row["old_invalidated"]
                                        and dict(gates(view)) == {"甲": "REJECT", "乙": "ACCEPT"})
            row["final_questions"] = int(bool(view["summary"]["question"]))
            rows.append(row)
            await api.request("end", {"session_id": view["session_id"]})
        return rows, api.samples


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path, default=ROOT)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--offline-cli", action="store_true")
    args = parser.parse_args()
    checkout = args.checkout.resolve()
    package = checkout / "platform/future_model/src/psychohistory"
    sys.path.insert(0, str(package.parent))
    rows, samples = asyncio.run(run(checkout, replay_cli if args.offline_cli else replay_api))
    counts = Counter()
    for row in rows:
        for key, value in row.items():
            if isinstance(value, (bool, int)):
                counts[key] += int(value)
    usage = resource.getrusage(resource.RUSAGE_CHILDREN if args.offline_cli else resource.RUSAGE_SELF)
    result = {
        "scope": "AUTHOR_SYNTHETIC_DEVELOPMENT", "cases": len(rows),
        "transport": "CLI_WITH_SOCKET_AUDIT" if args.offline_cli else "AUTHENTICATED_ASGI",
        "fixture_sha256": sha256(json.dumps(CASES, ensure_ascii=False).encode()).hexdigest(),
        "summary": dict(counts), "rows": rows,
        "timing_ms": {"median": round(median(samples), 3), "max": round(max(samples), 3)},
        "rss_linux_kib": usage.ru_maxrss if sys.platform.startswith("linux") else None,
        "source_sha256": source_hashes(package),
    }
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result["summary"], ensure_ascii=False))


if __name__ == "__main__":
    main()
