from hashlib import sha256
from pathlib import Path

import pytest

from psychohistory.decision_parser_registry import RawTurn, _ground
from psychohistory.decision_structured_language import load_candidate


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "data/cg02_competing_nominal_roles.tsv"
BASELINE = ROOT / "models/v15_documentary_source_fusion_zh.json"
BASELINE_SHA256 = "6a013ccafa82de896f0c97d54f575f1bb36a9b92f5021b6ca50f85c21350a494"
MANIFEST = ROOT / "models/v15_competing_nominal_roles_fusion_zh.json"
ROWS = [line.split("\t") for line in FIXTURE.read_text().splitlines() if line and not line.startswith("#")]


@pytest.fixture(scope="module")
def models():
    return (load_candidate(BASELINE, BASELINE_SHA256),
            load_candidate(MANIFEST, sha256(MANIFEST.read_bytes()).hexdigest()))


@pytest.mark.parametrize(("family", "reading", "subject", "metric", "time", "hypothesis", "text"), ROWS)
def test_families_keep_the_full_material_role_and_independent_scope(models, family, reading, subject, metric, time, hypothesis, text):
    raw = RawTurn(text, "author-competing-roles", 1, 0, 1)
    before, after = (_ground(text, model.parse(raw), closed_scalar=True) for model in models)
    if reading == "-":
        assert before == after, family
        return
    [row] = after
    assert row["reading"] == reading
    assert [row["parts"].get(key, {}).get("source", "-") for key in ("subject", "metric", "time")] == [subject, metric, time]
    scopes = {item["kind"]: item["source"] for item in row["scopes"]}
    assert scopes.get("hypothesis", "-") == hypothesis
    if reading == "conditional":
        assert row["kind"] == "upper_inclusive" and "guard" in scopes and "time" not in scopes
    else:
        assert row["kind"] == "none"
