from app.workflows import nodes
from app.workflows.confidence import calibrate_assessment
from app.workflows.nodes import build_report_node, validate_evidence_node
from app.workflows.investigation import build_investigation_graph
from app.schemas.report import InvestigationReportOut


def _ev(sf: str, ln: int, raw: str) -> dict:
    return {"source_file": sf, "line_number": ln, "raw": raw}


def test_confirmed_mechanism_with_unknown_underlying_cause_payment_scenario():
    """Payment Service scenario: pool exhaustion is confirmed, saturation cause is unknown."""
    imm = calibrate_assessment({
        "description": "Database connection pool exhausted (active=20/20), causing payment timeouts",
        "evidence_directness": "direct",
        "temporal_consistent": True,
        "supporting_evidence": [
            _ev("database-service.log", 7, "ERROR database-service Connection pool exhausted active=20 max=20"),
            _ev("payment-service.log", 10, "ERROR payment-service Database connection acquisition failed"),
        ],
        "contradictory_evidence": [],
        "alternative_explanations": [],
        "missing_evidence": [],
    })
    und = calibrate_assessment({
        "description": "",
        "evidence_directness": "none",
        "temporal_consistent": True,
        "supporting_evidence": [],
        "missing_evidence": ["Database query latency metrics", "Concurrent traffic volume"],
    })
    assert imm["confidence"] == "HIGH" and imm["status"] == "CONFIRMED"
    assert und["confidence"] == "UNKNOWN" and und["status"] == "UNKNOWN"


def test_confirmed_mechanism_and_independently_confirmed_underlying_cause():
    claim = {
        "description": "Long-running unindexed query held pool connections",
        "evidence_directness": "direct",
        "temporal_consistent": True,
        "supporting_evidence": [_ev("db.log", 1, "slow query 4500ms"), _ev("db.log", 2, "lock wait 4200ms")],
    }
    imm = calibrate_assessment({**claim, "description": "Pool exhausted"})
    und = calibrate_assessment(claim)
    assert imm["confidence"] == "HIGH" and und["confidence"] == "HIGH"
    assert imm["status"] == "CONFIRMED" and und["status"] == "CONFIRMED"


def test_weak_immediate_mechanism_evidence():
    res = calibrate_assessment({
        "description": "Possible timeout on checkout",
        "evidence_directness": "indirect",
        "temporal_consistent": True,
        "supporting_evidence": [_ev("app.log", 4, "WARN latency elevated")],
        "missing_evidence": ["Error logs"],
    })
    assert res["confidence"] == "LOW" and res["status"] == "UNCONFIRMED"


def test_conflicting_evidence_downgrades_underlying_cause():
    res = calibrate_assessment({
        "description": "Traffic spike saturated pool",
        "evidence_directness": "direct",
        "temporal_consistent": True,
        "supporting_evidence": [_ev("db.log", 5, "waiting_requests=14")],
        "contradictory_evidence": [_ev("gw.log", 8, "request_rate=normal"), _ev("gw.log", 9, "rps=12")],
    })
    assert res["confidence"] == "LOW" and res["status"] == "UNCONFIRMED"


def test_valid_citations_and_sufficient_flag_do_not_force_high_causal_confidence():
    report = build_report_node({
        "investigation_id": "inv-1",
        "evidence_status": "sufficient",
        "evidence_validation": {"verified_citations": 2, "invalid_citations": [], "limitations": []},
        "initial_analysis": {"incident_category": "resource_exhaustion", "severity": "HIGH", "affected_services": ["db"]},
        "investigation_findings": {
            "summary": "Pool exhausted",
            "findings": [],
            "immediate_mechanism": {
                "description": "Pool exhausted", "evidence_directness": "direct", "temporal_consistent": True,
                "supporting_evidence": [_ev("db.log", 1, "a"), _ev("db.log", 2, "b")],
            },
            "underlying_cause": {
                "description": "Possible connection leak", "evidence_directness": "indirect", "temporal_consistent": True,
                "supporting_evidence": [_ev("db.log", 3, "idle=0")],
                "missing_evidence": ["Heap/pool leak trace"],
            },
        },
        "recommendations": {"short_term_actions": [], "long_term_actions": [], "limitations": []},
    })["final_report"]
    assert report["immediate_mechanism_assessment"]["confidence"] == "HIGH"
    assert report["underlying_cause_assessment"]["confidence"] == "LOW"
    assert report["confidence"] == "MEDIUM"


def test_missing_evidence_and_invalid_citations_not_treated_as_proof():
    rec = {"source_file": "db.log", "line_number": 7, "raw": "Connection pool exhausted"}
    state = {
        "investigation_id": "inv-2", "all_records": [rec], "evidence_status": "sufficient",
        "investigation_findings": {
            "summary": "Pool exhausted", "findings": [],
            "immediate_mechanism": {
                "description": "Pool exhausted", "evidence_directness": "direct",
                "supporting_evidence": [_ev("db.log", 7, "Connection pool exhausted"), _ev("db.log", 8, "waiting")],
            },
            "underlying_cause": {
                "description": "Bad deployment", "evidence_directness": "direct",
                "supporting_evidence": [_ev("fake.log", 99, "hallucinated deploy")],
                "missing_evidence": ["Deploy audit log"],
            },
        },
    }
    validated = validate_evidence_node(state)
    report = build_report_node({**state, **validated, "initial_analysis": {}, "recommendations": {}})["final_report"]
    assert report["underlying_cause_assessment"]["confidence"] == "UNKNOWN"
    assert report["underlying_cause_assessment"]["status"] == "UNKNOWN"


def test_legacy_report_compatibility_and_graph_integration(monkeypatch):
    legacy = InvestigationReportOut.model_validate({
        "investigation_id": "legacy-1", "summary": "Old report", "incident_category": "db",
        "severity": "HIGH", "confidence": "HIGH", "created_at": "2026-12-16T00:00:00Z",
    })
    assert legacy.immediate_mechanism_assessment.confidence == "UNKNOWN"

    monkeypatch.setattr(nodes, "run_analysis", lambda s: {"incident_category": "db", "severity": "HIGH", "affected_services": ["db"]})
    monkeypatch.setattr(nodes, "run_resolution", lambda s: {"short_term_actions": [], "long_term_actions": [], "limitations": []})
    monkeypatch.setattr(nodes, "run_investigation", lambda s: {
        "summary": "Pool exhausted", "findings": [], "evidence_sufficient": True, "evidence_requests": [], "limitations": [],
        "immediate_mechanism": {
            "description": "Pool exhausted", "evidence_directness": "direct", "temporal_consistent": True,
            "supporting_evidence": [_ev("db.log", 1, "pool exhausted"), _ev("db.log", 2, "pool exhausted 2")],
        },
        "underlying_cause": {"description": "", "evidence_directness": "none", "missing_evidence": ["Traffic metrics"]},
    })
    res = build_investigation_graph().invoke({
        "investigation_id": "g-1", "all_records": [_ev("db.log", 1, "pool exhausted"), _ev("db.log", 2, "pool exhausted 2")],
        "log_statistics": {}, "event_groups": [], "selected_evidence": [], "initial_analysis": {},
        "investigation_findings": {}, "recommendations": {}, "evidence_requests": [], "retrieved_evidence": [],
        "newly_retrieved_evidence": [], "retry_count": 0, "evidence_validation": {}, "evidence_status": "", "final_report": {},
    })
    validated = InvestigationReportOut.model_validate(res["final_report"])
    assert validated.immediate_mechanism_assessment.confidence == "HIGH"
    assert validated.underlying_cause_assessment.confidence == "UNKNOWN"
