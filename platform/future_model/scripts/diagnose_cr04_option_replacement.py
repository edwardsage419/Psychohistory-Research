"""Compare explicit source-bound option replacement and downstream author controls."""

from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import DIGEST, ROOT, call, create_conversation_root
from evaluate_v07_public import CORPORA, load_corpus
from psychohistory.decision_conversation import option_id
from psychohistory.decision_conversation_api import invoke
from psychohistory.decision_semantics import source_anchor


OLD = "转去调度部"
NEW = "申请培训岗"
MEASUREMENTS = "留在维修部每周到岗1天。转去调度部每周到岗4天。我每周最多到岗2天。"
REPLACEMENT = re.compile(r"(?:这项|这个方案)?(?:先)?(?:撤掉|移除|撤回)[，,]\s*改成"
                         r"(?:「(?P<quoted>[^」]+)」|(?P<plain>[^，,。！？!?；;「」]+))[。！!]?")
NONGROUNDING = re.compile(r"如果|除非|或|是否|可能|不确定|仅供|据说|只在|再说|[？?]|吗$")


def propose(text, options):
    body = text.strip()
    offset = len(text) - len(text.lstrip())
    known = {item["label"]: item for item in options}
    matches = [(label, match) for label in known if body.startswith(label)
               and (match := REPLACEMENT.fullmatch(body[len(label):]))]
    if len(matches) != 1:
        return None
    (label, match), = matches
    key = "quoted" if match["quoted"] else "plain"
    new = match[key]
    if (known[label]["status"] != "CONFIRMED" or new in known or not 1 <= len(new) <= 100 or new != new.strip()
            or NONGROUNDING.search(new)):
        return None
    digest = sha256(text.encode()).hexdigest()
    return {"prior_id": known[label]["id"], "old": source_anchor(label, offset, digest),
            "new": source_anchor(new, offset + len(label) + match.start(key), digest), "authority": "NONE"}


def fully_checked(hub, view):
    return call(hub, "confirm", view, claim_ids=[item["id"] for item in view["claims"] if item["status"] == "PROVISIONAL"],
                option_ids=[item["id"] for item in view["options"]], accept_context=True)


def labels(view):
    return [item["label"] for item in view["options"]]


def fixed_public(hub, episode):
    before, change = (turn["text"] for turn in episode["turns"])
    initial = call(hub, "start", question=before)
    assert propose(change, initial["options"]) is None
    checked = fully_checked(hub, initial)
    candidate = propose(change, checked["options"])
    assert candidate["old"]["source"] == OLD and candidate["new"]["source"] == NEW
    assert candidate["authority"] == "NONE"
    after = call(hub, "turn", checked, text=change)
    assert labels(after) == labels(checked)
    native_state = deepcopy(after["state"])
    native_state["options"] = [option for option in native_state["options"] if option["label"] != OLD]
    native_state["options"].append({"id": option_id(NEW), "label": NEW})
    identity = {key: after[key] for key in ("session_id", "session_instance", "revision")}
    edited = invoke(hub, "analyze", {**identity, "state": native_state, "confirmed": True}, release=True)
    assert labels(edited) == ["留在维修部", OLD, NEW]
    call(hub, "end", edited)

    positive = (change, f"{OLD}撤掉，改成{NEW}。", f"{OLD}这项移除，改成「{NEW}」。",
                "留在维修部这项撤回，改成「参加技能培训」！")
    negative = (
        f"如果要{OLD}这项先撤掉，改成{NEW}。", f"同事建议{change}", f"“{change}”",
        f"{OLD}这项先撤掉，改成{NEW}吗？", f"{OLD}这项先撤掉，改成{NEW}，仅供参考。",
        f"{OLD}这项先撤掉，改成{NEW}或等两个月。", f"{OLD}这项先撤掉，改成「{NEW}吗？」。",
        "那个方案先撤掉，改成申请培训岗。",
        f"{OLD}这项先撤掉，改成留在维修部。", "转去后勤部这项先撤掉，改成申请培训岗。",
    )
    for text in positive:
        receipt = propose(text, checked["options"])
        assert receipt and receipt["authority"] == "NONE"
        for anchor in (receipt["old"], receipt["new"]):
            span = anchor["span"]
            assert anchor["source"] == text[span["start"]:span["end"]]
    assert all(propose(text, checked["options"]) is None for text in negative)
    return {"native_after_text": labels(after), "native_after_structured_edit": labels(edited),
            "suggestion": {key: candidate[key] for key in ("old", "new", "authority")},
            "positive_controls": len(positive), "negative_controls": len(negative), "unconfirmed_refused": True}


def screening(row):
    return {item["label"]: item["status"] for item in row.analysis["feasibility"]}


def projection_controls(hub, original):
    view = call(hub, "start", question=original)
    view = fully_checked(hub, call(hub, "turn", view, text=MEASUREMENTS))
    assert {item["label"]: item["status"] for item in view["analysis"]["feasibility"]} == {
        "留在维修部": "ACCEPT", OLD: "REJECT",
    }
    row = deepcopy(hub._read(view["session_id"], view["revision"], view["session_instance"]))
    retired = row.options.pop(option_id(OLD))
    added = option_id(NEW)
    row.options[added] = {"id": added, "label": NEW, "status": "CONFIRMED"}
    hub._compute(row)
    replaced = screening(row)
    assert replaced == {"留在维修部": "ACCEPT", NEW: "UNRESOLVED"}
    assert OLD in row.semantic_turns[-1]["reference_pair"]

    row.options[retired["id"]] = retired
    hub._compute(row)
    reused = screening(row)
    assert reused[OLD] == "REJECT" and reused[NEW] == "UNRESOLVED"
    call(hub, "end", view)
    return {"exact_retirement": replaced, "old_reference_pair_retained": True,
            "readding_same_identity_reuses_old_measurement": reused[OLD] == "REJECT"}


def main():
    [case] = [episode for source in CORPORA for episode in load_corpus(*source) if episode["id"] == "S01"]
    with TemporaryDirectory(prefix="ph-cr04-option-identity-") as directory:
        hub = create_conversation_root(Path(directory), candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)
        result = {"corpora": dict(CORPORA), "model_sha256": DIGEST, "public": fixed_public(hub, case),
                  "projection": projection_controls(hub, case["turns"][0]["text"])}
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
