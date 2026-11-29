"""Compare result topology with separately checked branch eligibility."""
import json
import re

from diagnose_cr02_coordinated_targets import CLASSES, CONNECTIVE, bounded
from diagnose_cr02_coordinated_transfer import run as transfer

PART = r"[^，,；;。！？!?]+"
STRUCTURE = re.compile(
    rf"(?P<outer>(?:如果|若){PART})[，,](?P<inner>(?:如果|若){PART})[，,]"
    rf"(?P<left>[\u4e00-\u9fff]{{1,12}}就{PART}?)[，,]?"
    rf"(?P<link>或者|并且|或|而且)(?P<right>{PART})[。.]?"
)
QUOTED = re.compile(r"[「」『』“”‘’\"《》]")
UNASSERTED = re.compile(r"听说|转述|据说|也许|大概|可能|(?:只是|仅为|仅是)(?:样稿|示例|草稿)$")
NEW_CONTROLS = (
    ("mixed_subject", "若道路结冰，若预约取消，", "邻居就送我回去", "或者", "我步行回家", True),
    ("omitted_right", "如果雨势变大，如果仓库关闭，", "我就不去取件", "并且", "改到次日取件", True),
    ("lexical_report", "如果临时停电，如果保全启动，", "管理员就报告损失", "并且", "我登记设备", True),
    ("short_link", "若换乘站关闭，若公交停驶，", "我就改走西门", "或", "同事来接我", True),
    ("reported_left", "如果临时停电，如果保全启动，", "我就转述维修建议", "或者", "同事登记设备", False),
    ("quote_right", "如果下雨，如果仓库关闭，", "我就取消取件", "并且", "我记录“到仓库取件”", False),
    ("modal_left", "如果结冰，如果公交停驶，", "我就可能改走西门", "或者", "同事来接我", False),
    ("estimated_right", "若站台封闭，若公交停驶，", "我就改走西门", "或者", "我估计同事会来接我", False),
    ("other_connective", "若发生故障，若应急通道关闭，", "我就留在原处", "以及", "同事通知管理员", True),
)


def topology(text, *, inspect_branches):
    match = STRUCTURE.fullmatch(text)
    if match is None or len(list(CONNECTIVE.finditer(text))) != 1:
        return None
    if inspect_branches and any(
        QUOTED.search(match[key]) or UNASSERTED.search(match[key]) for key in ("outer", "inner", "left", "right")
    ):
        return None
    return [CLASSES[match["link"]], *[list(match.span(key)) for key in ("left", "link", "right")]]


def author_cases():
    for name, guards, left, link, right, positive in NEW_CONTROLS:
        text = f"{guards}{left}，{link}{right}。"
        left_end = len(guards) + len(left)
        link_end = left_end + 1 + len(link)
        expected = [{"以及": "AND", **CLASSES}[link], [len(guards), left_end],
                    [left_end + 1, link_end], [link_end, link_end + len(right)]] if positive else None
        yield name, {"text": text, "expected": expected}


def evaluate(cases):
    arms = {"frozen": bounded, "topology": lambda text: topology(text, inspect_branches=False),
            "branch_local": lambda text: topology(text, inspect_branches=True)}
    rows = {name: {**case, **{arm: predict(case["text"]) for arm, predict in arms.items()}}
            for name, case in cases.items()}
    positive = [row for row in rows.values() if row["expected"] is not None]
    abstain = [row for row in rows.values() if row["expected"] is None]
    return {"cases": rows, "positives": len(positive), "abstentions": len(abstain),
            "scores": {arm: {"exact": sum(row[arm] == row["expected"] for row in positive),
                             "false_proposals": sum(row[arm] is not None for row in abstain)}
                       for arm in arms}}


if __name__ == "__main__":
    print(json.dumps({"transfer": evaluate(transfer()["cases"]),
                      "author_controls": evaluate(dict(author_cases()))}, ensure_ascii=False, indent=2))
