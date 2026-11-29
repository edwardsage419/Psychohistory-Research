"""Compare global exclusion and branch-local readings of two ambiguous markers."""
import json
import re

from compare_cr02_branch_eligibility import QUOTED, STRUCTURE, UNASSERTED, author_cases, topology
from diagnose_cr02_coordinated_targets import CLASSES
from diagnose_cr02_coordinated_transfer import run as transfer

PUNCTUATED_LINK = "[，,](?P<link>或者|并且|而且|以及|或)"
REVISED = re.compile(STRUCTURE.pattern.replace("[，,]?(?P<link>或者|并且|或|而且)", PUNCTUATED_LINK))
LINK = re.compile("或者|并且|而且|以及|或")
ESTIMATE_ACTION = re.compile(r"(?:就|先|再|重新)估计(?:一下)?(?:维修费用|返程时间|剩余工时)$")
PREFIX = "若站台封闭，若公交停驶，"
CASES = (
    ("action_left", "我就估计一下维修费用", "并且", "同事联络车站", "AND"),
    ("action_right", "我就联络车站", "并且", "同事先估计返程时间", "AND"),
    ("prediction_right", "我就联络车站", "或者", "我估计同事会迟到", None),
    ("prediction_left", "我就估计同事会迟到", "或者", "我联络车站", None),
    ("ambiguous_estimate", "我就联络车站", "并且", "我估计额外费用", None),
    ("explicit_clause", "我就联络车站", "以及", "同事通知家人", "AND"),
    ("bare_list", "我就携带车票", "以及", "身份证", None),
    ("possessive_list", "我就携带车票", "以及", "我的身份证", None),
    ("embedded_list", "我就携带车票以及身份证", "并且", "同事联络车站", "AND"),
    ("three_branches", "我就联络车站", "以及", "同事通知家人，或者我直接回家", None),
    ("novel_action_object", "我就重新估计木料用量", "并且", "同事登记缺口", "AND"),
)


def predict(text, *, global_exclusion):
    match = REVISED.fullmatch(text) or STRUCTURE.fullmatch(text)
    if not match:
        return None
    left, right = match["left"], match["right"]
    if any(LINK.search(match[key]) for key in ("outer", "inner", "right")):
        return None
    # Embedded lists in the first result are retained only with an explicit
    # comma boundary for the actual result-level connective.
    internal = [token[0] for token in LINK.finditer(left)]
    if internal and (any(token != "以及" for token in internal) or text[match.start("link") - 1] not in "，,"):
        return None
    if match["link"] == "以及" and not re.fullmatch(r"(?:我|同事|家人|站方)[\u4e00-\u9fff]{2,}", right):
        return None
    if any(QUOTED.search(match[key]) or UNASSERTED.search(match[key]) for key in ("outer", "inner", "left", "right")):
        return None
    if global_exclusion and "估计" in text:
        return None
    if any("估计" in match[key] for key in ("outer", "inner")):
        return None
    if any("估计" in branch and not ESTIMATE_ACTION.search(branch) for branch in (left, right)):
        return None
    return [{"以及": "AND", **CLASSES}[match["link"]],
            *[list(match.span(key)) for key in ("left", "link", "right")]]


def new_cases():
    for name, left, link, right, kind in CASES:
        text = f"{PREFIX}{left}，{link}{right}。"
        left_end = len(PREFIX) + len(left)
        right_start = left_end + 1 + len(link)
        expected = [kind, [len(PREFIX), left_end], [left_end + 1, right_start],
                    [right_start, right_start + len(right)]] if kind else None
        yield name, {"text": text, "expected": expected}


def evaluate(cases):
    arms = {"prior": lambda text: topology(text, inspect_branches=True),
            "global": lambda text: predict(text, global_exclusion=True),
            "local": lambda text: predict(text, global_exclusion=False)}
    rows = {name: {**case, **{arm: method(case["text"]) for arm, method in arms.items()}}
            for name, case in cases.items()}
    positive = [row for row in rows.values() if row["expected"] is not None]
    negative = [row for row in rows.values() if row["expected"] is None]
    return {"positives": len(positive), "abstentions": len(negative), "cases": rows,
            "scores": {arm: {"exact": sum(row[arm] == row["expected"] for row in positive),
                             "false_proposals": sum(row[arm] is not None for row in negative)}
                       for arm in arms}}


if __name__ == "__main__":
    print(json.dumps({"transfer": evaluate(transfer()["cases"]), "previous_author": evaluate(dict(author_cases())),
                      "marker_controls": evaluate(dict(new_cases()))}, ensure_ascii=False, indent=2))
