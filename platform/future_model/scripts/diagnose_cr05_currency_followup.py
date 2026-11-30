"""Compare scoped currency-only clarification with a full monthly restatement."""

from hashlib import sha256
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import DIGEST, ROOT, call, create_conversation_root
from evaluate_v07_public import CORPORA, load_corpus
from psychohistory.decision_language import _COUNT, _SENTENCE_ENDS, _parts
from psychohistory.decision_semantics import source_anchor


CLARIFICATION = "房租加停车合计上限的币种是人民币。"
_CURRENCY_ONLY = re.compile(
    r"房租(?:与|和|加|及)停车(?:费)?(?:的)?(?:合计|总额)上限(?:的)?币种(?:是|为)(?P<unit>人民币|CNY)[。！!]?"
)
_ORIGINAL = re.compile(rf"房租(?:与|和|加|及)停车(?:费)?(?:合计)?(?:每月|按月)(?:最多|不超过|必须低于|低于|少于)\s*{_COUNT}")
_QUALIFIER = re.compile(r"^(?:(?:但(?:是)?|不过)\s*)?(?:这(?:个|项|条)?(?:上限|要求|说法)?|该上限)?"
                        r"(?:只(?:到|在|对|适用|用于)|仅(?:到|在|对|适用|用于)|只是(?:个|一个)?(?:例子|假设|示例)|"
                        r"仅供参考|由(?:房东|同事)提出|是(?:房东|同事)(?:说的|的假设|的建议)|前提是|作废)")


def candidate(before, after, text):
    source = _CURRENCY_ONLY.fullmatch(text.strip())
    latest = after["semantic"]["turns"][-1]["raw_turn"]
    if source is None or sha256(text.encode()).hexdigest() != latest["raw_sha256"]:
        return None
    active = {(item["id"], item["source"]) for item in before["semantic"]["blocking_obligations"]}
    texts = (item["text"] for item in before["dialogue"] if item["role"] == "user")
    matches = []
    history = list(zip(texts, before["semantic"]["turns"], strict=True))
    qualified = [any(_QUALIFIER.match(clause) for sentence, _ in _parts(raw_text, _SENTENCE_ENDS, protect_groups=True)
                     for clause, _ in _parts(sentence, "，,", protect_groups=True)) for raw_text, _ in history]
    for index, (raw_text, turn) in enumerate(history):
        prior = turn["raw_turn"]
        if (any(qualified[index:]) or prior["session_instance"] != latest["session_instance"]
                or prior["authority_generation"] != latest["authority_generation"]
                or sha256(raw_text.encode()).hexdigest() != prior["raw_sha256"]):
            continue
        for item in turn["obligations"]:
            repair = item.get("repair")
            original = item["source"]
            span = item["span"]
            if (repair and item["hard"] and item["reason"] == "VERIFY_CURRENCY"
                    and repair["field"] == "rent_parking_max" and repair["operator"] in {"<", "<="}
                    and not item["subject"] and not item["condition"] and not item["reference"]
                    and (item["id"], original) in active
                    and raw_text[span["start"]:span["end"]] == original and _ORIGINAL.fullmatch(original)):
                matches.append({"revision": prior["revision"], "anchor": source_anchor(original, span["start"], prior["raw_sha256"]),
                                "value": repair["value"], "operator": repair["operator"]})
    if len(matches) != 1:
        return None
    [prior] = matches
    offset = len(text) - len(text.lstrip())
    return {"prior": prior, "currency_anchor": source_anchor(source["unit"], offset + source.start("unit"), latest["raw_sha256"]),
            "unit": "CNY/month", "authority": "NONE"}


def readback(view):
    return {"claims": [[item["field"], item["value"], item["unit"], item["status"]] for item in view["claims"]],
            "blockers": [[item["source"], item["reason"]] for item in view["semantic"]["blocking_obligations"]],
            "analysis": view["analysis"] is not None}


def replay(hub, older, current, *, confirm_restatement=False):
    first, *continuations = older
    before = call(hub, "start", question=first)
    for text in continuations:
        before = call(hub, "turn", before, text=text)
    after = call(hub, "turn", before, text=current)
    result = {"proposal": candidate(before, after, current), "native_turn": readback(after)}
    if confirm_restatement:
        [claim] = [item for item in after["claims"] if item["field"] == "rent_parking_max" and item["status"] == "PROVISIONAL"]
        after = call(hub, "confirm", after, claim_ids=[claim["id"]])
        result["native_confirmation"] = readback(after)
    call(hub, "end", after)
    return result


def main():
    [episode] = [row for source in CORPORA for row in load_corpus(*source) if row["id"] == "L01"]
    first, parking = [row["text"] for row in episode["turns"]]
    controls = {
        "independent_parking_report": ((first, parking), CLARIFICATION, True),
        "independent_currency_budget": ((first + "另有500元短期预算。",), CLARIFICATION, True),
        "unqualified_currency": ((first,), "是人民币。", False),
        "rent_only": ((first,), "房租的币种是人民币。", False),
        "other_currency": ((first,), CLARIFICATION.replace("人民币", "美元"), False),
        "conditional_current": ((first,), "如果留下，" + CLARIFICATION, False),
        "reported_current": ((first,), "同事说，" + CLARIFICATION, False),
        "question_current": ((first,), CLARIFICATION.removesuffix("。") + "吗？", False),
        "two_original_bounds": ((first, "房租加停车每月最多五千。"), CLARIFICATION, False),
        "no_bound": (("房租三千六，车位待确定。",), CLARIFICATION, False),
        "no_period": (("房租加停车最多四千。",), CLARIFICATION, False),
        "other_period": (("房租加停车每年最多四千。",), CLARIFICATION, False),
        "reported_prior": (("房东说，房租加停车每月最多四千。",), CLARIFICATION, False),
        "conditional_prior": (("如果留下，房租加停车每月最多四千。",), CLARIFICATION, False),
        "other_actor_with_unfamiliar_wording": (("房主希望房租加停车每月最多四千。",), CLARIFICATION, False),
        "same_turn_example": (("房租加停车每月最多四千。这个上限只是一个例子。",), CLARIFICATION, False),
        "later_example": ((first, "这个上限只是个例子。"), CLARIFICATION, False),
        "scope_suffix": (("房租加停车每月最多四千，只到六月。",), CLARIFICATION, False),
    }
    with TemporaryDirectory(prefix="ph-cr05-currency-followup-") as folder:
        hub = create_conversation_root(Path(folder), candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)
        named = replay(hub, (first,), CLARIFICATION)
        assert named["proposal"]["prior"]["value"] == "4000"
        assert not named["native_turn"]["claims"] and len(named["native_turn"]["blockers"]) == 2
        full = replay(hub, (first,), "房租加停车每月最多四千元。", confirm_restatement=True)
        assert full["native_confirmation"]["claims"] == [["rent_parking_max", "4000", "yuan/month", "USER_CONFIRMED"]]
        assert full["native_confirmation"]["blockers"] == []
        probes = {name: replay(hub, past, current) for name, (past, current, _) in controls.items()}
    for name, (_, _, expected) in controls.items():
        assert bool(probes[name]["proposal"]) == expected, name
    assert not any(row["native_turn"]["analysis"] for row in [named, full, *probes.values()])
    print(json.dumps({"model_sha256": DIGEST, "named": named, "restated": full, "controls": probes},
                     ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
