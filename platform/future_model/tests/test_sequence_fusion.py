from hashlib import sha256
import json
from pathlib import Path
import shutil

import pytest

from psychohistory.decision_conversation_api import create_conversation_root, invoke
from psychohistory.decision_structured_language import load_candidate


MODELS = Path(__file__).resolve().parents[1] / "models"
MANIFEST = MODELS / "v15_sequence_fusion_zh.json"
DIGEST = sha256(MANIFEST.read_bytes()).hexdigest()
KEY = "sequence_fusion_zh@0.15.1"


@pytest.mark.parametrize("text, expected", [
    ("102分钟是实测的苗圃灌溉延时", [("102分钟", "measurement", "direct")]),
    ("室内乐团可以接受的联排时长至多有137小时", [("137小时", "upper_inclusive", "direct")]),
    ("重新测完后，后者的夹具厚度改为六毫米。", [("六毫米", "revision", "conditional")]),
    ("九十秒是冰芯分装的实测用时吗？", [("九十秒", "none", "question")]),
])
def test_opt_in_fusion_returns_anchored_proposals_without_authority(tmp_path, text, expected):
    hub = create_conversation_root(tmp_path, candidate_model=MANIFEST, candidate_sha256=DIGEST)
    view = invoke(hub, "start", {"question": text}, release=True)
    [proposal] = [item for item in view["semantic"]["turns"][0]["alternative_parses"] if item["key"] == KEY]
    assert proposal["authority"] == "NONE"
    assert [(item["parts"]["quantity"]["source"], item["kind"], item["reading"])
            for item in proposal["candidates"]] == expected
    assert not view["state"]["confirmed"] and view["analysis"] is None


@pytest.mark.parametrize("changed_component", ("sequence", "structured"))
def test_fusion_checks_both_weight_digests(tmp_path, changed_component):
    manifest = Path(shutil.copy(MANIFEST, tmp_path))
    payload = json.loads(manifest.read_text())
    for component in ("sequence", "structured"):
        path = MODELS / payload[component]["file"]
        shutil.copy(path, tmp_path)
    path = tmp_path / payload[changed_component]["file"]
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ValueError, match="size or digest mismatch"):
        load_candidate(manifest, DIGEST)


def test_fusion_manifest_requires_local_sibling_weight_files(tmp_path):
    payload = json.loads(MANIFEST.read_text())
    payload["sequence"]["file"] = "../v15_sequence_zh.json"
    manifest = tmp_path / "fusion.json"
    data = json.dumps(payload).encode()
    manifest.write_bytes(data)
    with pytest.raises(ValueError, match="sibling"):
        load_candidate(manifest, sha256(data).hexdigest())


def test_scope_alignment_reconciles_compatible_roles_in_a_single_quantity_frame(tmp_path):
    manifest = MODELS / "v15_scope_fusion_zh.json"
    hub = create_conversation_root(tmp_path, candidate_model=manifest, candidate_sha256=sha256(manifest.read_bytes()).hexdigest())
    question = "合作社说，明年夏天东坡地的地租可能高于九百元。"
    view = invoke(hub, "start", {"question": question}, release=True)
    [parser] = [item for item in view["semantic"]["turns"][0]["alternative_parses"]
                if item["key"] == "sequence_fusion_zh@0.15.2"]
    [candidate] = parser["candidates"]
    assert [(item["kind"], item["source"]) for item in candidate["scopes"]] == [
        ("speaker", "合作社"), ("time", "明年夏天"), ("uncertainty", "可能"),
    ]
    assert candidate["parts"]["metric"]["source"] == "地租"
    assert candidate["parts"]["subject"]["source"] == "东坡地"
    assert (candidate["kind"], candidate["reading"], parser["authority"]) == ("none", "estimated", "NONE")
    assert view["analysis"] is None and not view["state"]["confirmed"]


def test_fitted_role_ranking_is_available_as_source_grounded_readback(tmp_path):
    manifest = MODELS / "v15_role_fusion_zh.json"
    hub = create_conversation_root(tmp_path, candidate_model=manifest, candidate_sha256=sha256(manifest.read_bytes()).hexdigest())
    text = "微光展的实地布置恰好一小时三十分钟，但琉璃展的撤场准备不能少过两小时。"
    view = invoke(hub, "start", {"question": text}, release=True)
    [parser] = [item for item in view["semantic"]["turns"][0]["alternative_parses"]
                if item["key"] == "sequence_fusion_zh@0.15.3"]
    [candidate] = [item for item in parser["candidates"] if item["parts"]["quantity"]["source"] == "一小时三十分钟"]
    assert (candidate["kind"], candidate["reading"], parser["authority"]) == ("measurement", "direct", "NONE")
    for role, value in (("subject", "微光展"), ("metric", "实地布置"), ("operator", "恰好")):
        part = candidate["parts"][role]
        assert text[part["span"]["start"]:part["span"]["end"]] == part["source"] == value
    assert not view["claims"] and view["analysis"] is None
