"""Measure right-endpoint limits using fictional context pairs."""
import json
import re

from compare_cr02_nominal_heads import scope_candidate

NOMINAL_FRAME = re.compile(r"(?:携带|归档|查看)")
ACTION_FRAME = re.compile(r"(?:先|再|随后|分别|同时)")


CASES = (
    ("我就先通知站方", "同事登记名单", "ACTION"),
    ("我就归档车票", "同事登记名单", "AMBIGUOUS"),
    ("我就先通知站方", "家人联络记录", "AMBIGUOUS"),
    ("我就归档车票", "家人联络记录", "NOMINAL"),
    ("我就携带身份证", "站方登记表", "NOMINAL"),
    ("我就分别处理退款", "管理员整理回执", "ACTION"),
    ("我就查看旧流程", "管理员整理回执", "AMBIGUOUS"),
    ("我就核对车票", "志愿者再核对名单", "ACTION"),
    ("我就通知车站", "馆员随后清点资料", "ACTION"),
    ("我就携带车票", "馆员随后清点的资料", "NOMINAL"),
    ("我就归档车票", "站方先登记名单", "ACTION"),
    ("我就携带车票", "站方先登记名单的记录", "NOMINAL"),
    ("我就通知站方", "同事再核对旧站的名单", "ACTION"),
    ("我就归档车票", "站方同时段值班表", "NOMINAL"),
)


def contextual(left, right):
    if "的" in right or re.search(r"(?:登记表|联络记录)$", right):
        return False
    if ACTION_FRAME.search(right):
        return True
    return scope_candidate(right) and not NOMINAL_FRAME.search(left) and bool(ACTION_FRAME.search(left))


def main():
    rows = [{"left": left, "right": right, "role": role,
             "local": scope_candidate(right), "contextual": contextual(left, right)}
            for left, right, role in CASES]
    scores = {
        method: {
            role: sum(row[method] and row["role"] == role for row in rows)
            for role in ("ACTION", "NOMINAL", "AMBIGUOUS")
        }
        for method in ("local", "contextual")
    }
    print(json.dumps({"scores": scores, "cases": rows}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
