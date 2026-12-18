from app.workflows import nodes
from app.workflows.investigation import build_investigation_graph


def _base_state() -> dict:
    records = [
        {
            "timestamp": "2026-12-16T10:00:02", "severity": "ERROR", "service": "payment-service",
            "message": "Database connection timeout", "pattern": "Database connection timeout",
            "request_id": "REQ-101", "source_file": "payment.txt", "line_number": 2,
            "raw": "2026-12-16 10:00:02 ERROR payment-service Database connection timeout",
        },
        {
            "timestamp": "2026-12-16T10:00:05", "severity": "WARNING", "service": "database-service",
            "message": "Connection pool exhausted", "pattern": "Connection pool exhausted",
            "request_id": None, "source_file": "database.txt", "line_number": 5,
            "raw": "2026-12-16 10:00:05 WARN database-service Connection pool exhausted",
        },
    ]
    return {
        "investigation_id": "inv-graph", "all_records": records,
        "log_statistics": {"total_entries": 2, "error_count": 1}, "event_groups": [],
        "selected_evidence": [records[0]], "initial_analysis": {}, "investigation_findings": {},
        "recommendations": {}, "evidence_requests": [], "retrieved_evidence": [],
        "newly_retrieved_evidence": [], "retry_count": 0, "evidence_validation": {},
        "evidence_status": "", "final_report": {},
    }


def _mock_analysis_and_resolution(monkeypatch):
    monkeypatch.setattr(nodes, "run_analysis", lambda s: {
        "incident_category": "Database Connectivity", "severity": "HIGH",
        "affected_services": ["payment-service", "database-service"],
        "initial_observations": ["Repeated DB timeouts"], "investigation_targets": ["Connection pool"],
    })
    monkeypatch.setattr(nodes, "run_resolution", lambda s: {
        "short_term_actions": [{"action": "Increase pool", "reason": "Fix timeouts", "priority": "HIGH"}],
        "long_term_actions": [{"action": "Add metrics", "reason": "Visibility", "priority": "MEDIUM"}],
        "limitations": [],
    })


def test_graph_retrieval_and_citation_validation(monkeypatch):
    _mock_analysis_and_resolution(monkeypatch)
    calls = {"n": 0}

    def fake_investigation(_state: dict) -> dict:
        calls["n"] += 1
        if calls["n"] == 1:
            return {
                "summary": "Need pool logs", "findings": [], "evidence_sufficient": False,
                "evidence_requests": [{"target": "database-service", "keywords": ["pool exhausted"], "reason": "Check pool"}],
                "limitations": [],
            }
        return {
            "summary": "Pool exhaustion caused timeouts.",
            "findings": [{
                "hypothesis": "Pool exhausted", "status": "confirmed", "explanation": "Matched.",
                "supporting_evidence": [
                    {"source_file": "database.txt", "line_number": 5, "raw": "Connection pool exhausted"},
                    {"source_file": "fake.txt", "line_number": 99, "raw": "hallucinated"},
                ],
            }],
            "evidence_sufficient": True, "evidence_requests": [], "limitations": [],
        }

    monkeypatch.setattr(nodes, "run_investigation", fake_investigation)
    res = build_investigation_graph().invoke(_base_state())
    assert calls["n"] == 2 and res["retry_count"] == 1
    assert res["evidence_validation"]["verified_citations"] == 1
    assert res["evidence_validation"]["invalid_citations"] == ["fake.txt:99"]
    assert res["final_report"]["confidence"] == "MEDIUM"


def test_graph_respects_four_retry_limit(monkeypatch):
    _mock_analysis_and_resolution(monkeypatch)
    calls = {"n": 0}

    def always_insufficient(_state: dict) -> dict:
        calls["n"] += 1
        return {
            "summary": "Still missing", "findings": [], "evidence_sufficient": False,
            "evidence_requests": [{"target": "all", "keywords": ["timeout"], "reason": "more"}],
            "limitations": [],
        }

    monkeypatch.setattr(nodes, "run_investigation", always_insufficient)
    res = build_investigation_graph().invoke(_base_state())
    assert res["retry_count"] == 4 and calls["n"] == 5
    assert res["final_report"]["confidence"] == "LOW"
