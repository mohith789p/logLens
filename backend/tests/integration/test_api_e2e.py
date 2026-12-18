from pathlib import Path
from fastapi.testclient import TestClient

from app.workflows import nodes
from tests.integration.conftest import auth_headers


def test_auth_register_login_and_me(client: TestClient):
    headers = auth_headers(client, "dev@loglens.io")
    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200 and me.json()["email"] == "dev@loglens.io"

    login = client.post("/api/auth/login", json={"email": "dev@loglens.io", "password": "password123"})
    assert login.status_code == 200 and "access_token" in login.json()


def test_upload_validation_and_empty_analyze_guard(client: TestClient, tmp_path: Path):
    headers = auth_headers(client, "ops@loglens.io")
    inv_id = client.post("/api/investigations", json={"title": "Validation"}, headers=headers).json()["id"]

    bad_ext = client.post(
        f"/api/investigations/{inv_id}/files",
        files=[("files", ("app.json", b"{}", "application/json"))],
        headers=headers,
    )
    assert bad_ext.status_code == 400
    assert client.post(f"/api/investigations/{inv_id}/analyze", headers=headers).status_code == 400

    log_bytes = b"2026-12-16 10:00:01 ERROR payment-service DB timeout\n"
    up = client.post(
        f"/api/investigations/{inv_id}/files",
        files=[("files", ("payment.txt", log_bytes, "text/plain"))],
        headers=headers,
    )
    assert up.status_code == 200
    assert (tmp_path / "storage" / "investigations" / inv_id / "payment.txt").read_bytes() == log_bytes


def test_end_to_end_investigation_and_report_with_mocked_agents(client: TestClient, monkeypatch):
    monkeypatch.setattr(nodes, "run_analysis", lambda s: {
        "incident_category": "Database Connectivity", "severity": "HIGH",
        "affected_services": ["payment-service"], "initial_observations": ["DB timeout"],
        "investigation_targets": ["Database pool"],
    })
    monkeypatch.setattr(nodes, "run_investigation", lambda s: {
        "summary": "Database connection timeout in payment-service.",
        "findings": [{
            "hypothesis": "DB unreachable", "status": "confirmed", "explanation": "Matched log.",
            "supporting_evidence": [{"source_file": "payment.txt", "line_number": 1, "raw": "Database connection timeout"}],
        }],
        "evidence_sufficient": True, "evidence_requests": [], "limitations": [],
    })
    monkeypatch.setattr(nodes, "run_resolution", lambda s: {
        "short_term_actions": [{"action": "Restart DB pool", "reason": "Recover", "priority": "HIGH"}],
        "long_term_actions": [{"action": "Add healthcheck", "reason": "Prevent", "priority": "MEDIUM"}],
        "limitations": [],
    })

    headers = auth_headers(client, "e2e@loglens.io")
    inv_id = client.post("/api/investigations", json={"title": "E2E"}, headers=headers).json()["id"]
    log_bytes = b"2026-12-16 10:00:01 ERROR payment-service Database connection timeout request_id=PAY-101\n"
    client.post(f"/api/investigations/{inv_id}/files", files=[("files", ("payment.txt", log_bytes, "text/plain"))], headers=headers)

    assert client.post(f"/api/investigations/{inv_id}/analyze", headers=headers).status_code == 200
    detail = client.get(f"/api/investigations/{inv_id}", headers=headers)
    assert detail.status_code == 200 and detail.json()["status"] == "completed"

    report = client.get(f"/api/investigations/{inv_id}/report", headers=headers)
    assert report.status_code == 200
    data = report.json()
    assert data["incident_category"] == "Database Connectivity"
    assert data["root_cause_findings"][0]["supporting_evidence"][0]["source_file"] == "payment.txt"
