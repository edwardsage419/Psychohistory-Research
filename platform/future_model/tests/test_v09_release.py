import json
import os
import subprocess
import sys

import pytest
from fastapi.testclient import TestClient

from psychohistory.api import create_app


def test_v09_api_requires_token_and_keeps_instance_bound_wire_protocol(tmp_path):
    token = "v09-release-test-token"
    prefix = "/api/v9/decisions"
    with TestClient(create_app(tmp_path, tmp_path, token=token)) as client:
        assert client.get(prefix + "/status").status_code == 401
        headers = {"Authorization": f"Bearer {token}"}
        caps = client.get(prefix + "/capabilities", headers=headers)
        assert caps.status_code == 200, caps.text
        assert caps.json()["platform_version"] == "0.9.0"
        assert caps.json()["conversation_contract"]["protocol"] == "0.8.0"

        start = client.post(prefix + "/start", headers=headers, json={
            "question": "预算最多3000元。A：费用3200元。B：费用2200元。",
            "cancel_nonce": "8" * 32,
        })
        assert start.status_code == 200, start.text
        view = start.json()
        assert view["result"]["protocol"] == "0.8.0"
        identity = {key: view[key] for key in ("session_id", "session_instance", "revision")}
        assert client.post(prefix + "/end", headers=headers, json=identity).status_code == 200


def test_v09_cli_reports_the_release_and_runs_without_http(tmp_path):
    request = {"operation": "capabilities", "data": {}}
    done = subprocess.run(
        [sys.executable, "-m", "psychohistory.cli", "--data", str(tmp_path), "decision-v09"],
        input=json.dumps(request), text=True, capture_output=True, timeout=15,
        env={**os.environ, "PYTHONPATH": "src"},
    )
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout)["platform_version"] == "0.9.0"


def test_v09_public_reference_is_opt_in_and_uses_no_personal_input(tmp_path, monkeypatch):
    from psychohistory import decision_public_facts as facts

    calls = []
    monkeypatch.setattr(facts, "_read_ecb_xml", lambda url: calls.append(url) or None)
    token = "v09-public-test-token"
    with TestClient(create_app(tmp_path, tmp_path, token=token),
                    headers={"Authorization": f"Bearer {token}"}) as client:
        prefix = "/api/v9/decisions/public-facts"
        payload = {"source_id": facts.SOURCE.id}
        assert client.get(prefix).json()["egress_allowed"] is False
        assert client.post(prefix + "/cached", json=payload).json()["status"] == "OFFLINE_UNAVAILABLE"
        assert client.post(prefix + "/refresh", json=payload).json()["status"] == "NETWORK_DISABLED"
        assert client.post(prefix + "/refresh", json={**payload, "allow_network": True,
                                                        "private_query": "工资"}).status_code == 422
        assert calls == []
        result = client.post(prefix + "/refresh", json={**payload, "allow_network": True})
        assert result.status_code == 200 and result.json()["authority"] == "NONE"
        assert calls == [facts.SOURCE.url]
        removed = client.post(prefix + "/withdraw", json={**payload, "confirmed": True})
        assert removed.json()["status"] == "WITHDRAWN"


def test_v09_grounded_budget_discovers_native_interval_method_as_advisory(tmp_path):
    token = "v09-discovery-test-token"
    with TestClient(create_app(tmp_path, tmp_path, token=token),
                    headers={"Authorization": f"Bearer {token}"}) as client:
        def start(question):
            response = client.post("/api/v9/decisions/start", json={"question": question})
            assert response.status_code == 200, response.text
            return response.json()

        grounded = start("预算别超过3000元。A：费用4000元。B：费用2000元。")
        method, = grounded["knowledge"]["methods"]
        assert (method["method"], method["authority"]) == ("c028_interval_feasibility@1.0.0", "NONE")
        obligation, = grounded["semantic"]["turns"][0]["obligations"]
        assert method["discovery_basis"] == [{"id": obligation["id"], "source": "预算别超过3000元"}]
        assert grounded["analysis"] is None
        assert start("同事的预算最多三千元。")["knowledge"]["methods"] == []


@pytest.mark.parametrize("update", ["revoke", "legacy_revision"])
def test_v09_saved_resource_changes_invalidate_dependent_session(tmp_path, update):
    from psychohistory.decision_records import DecisionRecords
    from psychohistory.decision_service import personal_data_root
    from test_decision_records import snapshot
    from test_decision_resources_records import resource_payload

    records = DecisionRecords(personal_data_root(tmp_path))
    consent = records.grant()["epoch"]
    state, analysis = snapshot()
    decision_id = state["decision_id"]
    records.save(consent, state, analysis, resource_state=resource_payload())
    grant = records.grant_resource_reuse(consent, decision_id, confirmed=True)
    body = {"epoch": consent, "decision_id": decision_id}
    token = "v09-reuse-test-token"
    with TestClient(create_app(tmp_path, tmp_path, token=token),
                    headers={"Authorization": f"Bearer {token}"}) as client:
        prefix = "/api/v9/decisions/"
        started = client.post(prefix + "start", json={"question": "比较 A 和 B"}).json()
        identity = {key: started[key] for key in ("session_id", "session_instance", "revision")}
        imported = client.post(prefix + "reuse_resources", json={**identity, **body, "reuse_epoch": grant["reuse_epoch"]})
        assert imported.status_code == 200 and imported.json()["resources"]["reused"]
        if update == "revoke":
            assert client.post(prefix + "resource-revoke", json=body).status_code == 403
            revoked = client.post(prefix + "resource-revoke", json={**body, "confirmed": True})
            assert revoked.status_code == 200 and revoked.json()["authorized"] is False
        else:
            state, _ = snapshot(decision_id, revision=2, deadline="无固定期限")
            state["constraints_confirmed"] = True
            state["objectives"] = [{"id": "time", "label": "节省时间", "unit": "小时", "direction": "min"}]
            advanced = client.post("/api/v4/decisions/save", json={"epoch": consent, "state": state})
            assert advanced.status_code == 200 and advanced.json()["revision"] == 2, advanced.text
        identity["revision"] = imported.json()["revision"]
        assert client.post(prefix + "analyze", json=identity).status_code == 404
        assert records.get(consent, decision_id)["snapshots"][0]["resource_state"] is not None
