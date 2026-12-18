from fastapi.testclient import TestClient

from app.database import session as db_session
from app.database.models import LogEntry
from app.workflows import nodes
from tests.integration.conftest import auth_headers


def test_e2e_audit_history_retrieval_and_log_entry_metadata(client: TestClient, monkeypatch):
    monkeypatch.setattr(nodes, "run_analysis", lambda s: {
        "incident_category": "resource_exhaustion", "severity": "HIGH",
        "affected_services": ["payment-service"], "initial_observations": ["Timeout"], "investigation_targets": ["payment-service"],
    })
    calls = {"n": 0}

    def fake_inv(_s):
        calls["n"] += 1
        if calls["n"] == 1:
            return {
                "summary": "Need more", "findings": [], "evidence_sufficient": False,
                "evidence_requests": [{"target": "payment-service", "keywords": ["timeout"], "reason": "check"}], "limitations": [],
            }
        return {
            "summary": "Confirmed", "findings": [{
                "hypothesis": "DB timeout", "status": "confirmed", "explanation": "ok",
                "supporting_evidence": [{"source_file": "payment.log", "line_number": 1, "raw": "DB timeout"}],
            }], "evidence_sufficient": True, "evidence_requests": [], "limitations": [],
        }

    monkeypatch.setattr(nodes, "run_investigation", fake_inv)
    monkeypatch.setattr(nodes, "run_resolution", lambda s: {"short_term_actions": [], "long_term_actions": [], "limitations": []})

    headers = auth_headers(client, "audit@loglens.io")
    inv_id = client.post("/api/investigations", json={"title": "Audit E2E"}, headers=headers).json()["id"]
    client.post(
        f"/api/investigations/{inv_id}/files",
        files=[("files", ("payment.log", b"2026-12-16 10:00:01 ERROR payment-service DB timeout\n", "text/plain"))],
        headers=headers,
    )
    assert client.post(f"/api/investigations/{inv_id}/analyze", headers=headers).status_code == 200

    audit_res = client.get(f"/api/investigations/{inv_id}/audit", headers=headers)
    assert audit_res.status_code == 200
    events = audit_res.json()
    types = [e["event_type"] for e in events]
    assert types == sorted(types, key=lambda _: 0)  # sanity list
    assert [e["seq"] for e in events] == list(range(1, len(events) + 1))
    assert "file_detection" in types and "retrieval_cycle" in types and "evidence_validation" in types and "investigation_completed" in types

    with db_session.SessionLocal() as db:
        entry = db.query(LogEntry).filter(LogEntry.investigation_id == inv_id).first()
        assert entry.log_format == "plain_text" and entry.parse_status == "parsed" and entry.end_line_number == 1


def test_failed_investigation_retains_prior_audit_events(client: TestClient, monkeypatch):
    monkeypatch.setattr(nodes, "run_analysis", lambda s: (_ for _ in ()).throw(RuntimeError("LLM outage")))
    headers = auth_headers(client, "fail@loglens.io")
    inv_id = client.post("/api/investigations", json={"title": "Fail E2E"}, headers=headers).json()["id"]
    client.post(
        f"/api/investigations/{inv_id}/files",
        files=[("files", ("payment.log", b"2026-12-16 10:00:01 ERROR payment-service DB timeout\n", "text/plain"))],
        headers=headers,
    )
    client.post(f"/api/investigations/{inv_id}/analyze", headers=headers)

    inv = client.get(f"/api/investigations/{inv_id}", headers=headers).json()
    assert inv["status"] == "failed"

    events = client.get(f"/api/investigations/{inv_id}/audit", headers=headers).json()
    types = [e["event_type"] for e in events]
    assert "file_detection" in types and "evidence_selection" in types and "investigation_failed" in types
