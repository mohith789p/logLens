from app.agents import resolution
from app.agents.recommendation_dedup import deduplicate_recommendations
from app.schemas.agents import ResolutionOutput


def test_exact_duplicate_in_both_lists():
    item = {"action": "Increase database connection pool size", "reason": "Pool exhausted", "priority": "HIGH", "prerequisites": ["Check DB"]}
    out = deduplicate_recommendations({"short_term_actions": [item], "long_term_actions": [item], "limitations": []})
    assert len(out["short_term_actions"]) == 1 and len(out["long_term_actions"]) == 0


def test_same_action_with_different_wording():
    out = deduplicate_recommendations({
        "short_term_actions": [{"action": "Increase the database connection pool size.", "reason": "Immediate headroom", "priority": "HIGH"}],
        "long_term_actions": [{"action": "Configure a higher maximum database connection pool size.", "reason": "Prevent future saturation", "priority": "MEDIUM"}],
    })
    assert len(out["short_term_actions"]) == 1 and len(out["long_term_actions"]) == 0
    assert "Immediate headroom" in out["short_term_actions"][0]["reason"]
    assert "Prevent future saturation" in out["short_term_actions"][0]["reason"]


def test_similar_wording_but_different_intended_actions():
    out = deduplicate_recommendations({
        "short_term_actions": [{"action": "Temporarily reduce unnecessary concurrent database work", "reason": "Shed load", "priority": "HIGH"}],
        "long_term_actions": [{"action": "Investigate and fix a confirmed connection leak", "reason": "Root fix", "priority": "HIGH"}],
    })
    assert len(out["short_term_actions"]) == 1 and len(out["long_term_actions"]) == 1


def test_same_component_with_different_remediation_objectives():
    out = deduplicate_recommendations({
        "short_term_actions": [{"action": "Increase database connection pool size", "reason": "Headroom", "priority": "HIGH"}],
        "long_term_actions": [{"action": "Monitor database connection pool utilization and alert at 80%", "reason": "Observability", "priority": "MEDIUM"}],
    })
    assert len(out["short_term_actions"]) == 1 and len(out["long_term_actions"]) == 1


def test_temporary_mitigation_and_distinct_permanent_fix():
    out = deduplicate_recommendations({
        "short_term_actions": [{"action": "Temporarily rate limit payment requests", "reason": "Protect DB", "priority": "MEDIUM"}],
        "long_term_actions": [{"action": "Implement circuit breaker and exponential backoff retry in payment-service", "reason": "Resilience", "priority": "MEDIUM"}],
    })
    assert len(out["short_term_actions"]) == 1 and len(out["long_term_actions"]) == 1


def test_duplicate_recommendations_preserve_evidence_references():
    out = deduplicate_recommendations({
        "short_term_actions": [{"action": "Increase database connection pool size", "reason": "R1", "priority": "MEDIUM", "supporting_evidence": [{"source_file": "db.log", "line_number": 7, "raw": "exhausted"}]}],
        "long_term_actions": [{"action": "Configure a higher maximum database connection pool size", "reason": "R2", "priority": "HIGH", "supporting_evidence": [{"source_file": "pay.log", "line_number": 10, "raw": "failed"}]}],
    })
    assert len(out["short_term_actions"]) == 1 and len(out["long_term_actions"]) == 0
    assert out["short_term_actions"][0]["priority"] == "HIGH"
    assert len(out["short_term_actions"][0]["supporting_evidence"]) == 2


def test_already_unique_and_empty_lists():
    empty = deduplicate_recommendations({"short_term_actions": [], "long_term_actions": []})
    assert empty["short_term_actions"] == [] and empty["long_term_actions"] == []

    uniq = deduplicate_recommendations({
        "short_term_actions": [{"action": "Restart payment-service pods", "reason": "Clear stuck sockets", "priority": "HIGH"}],
        "long_term_actions": [{"action": "Add connection leak detection", "reason": "Catch leaks", "priority": "MEDIUM"}],
    })
    assert len(uniq["short_term_actions"]) == 1 and len(uniq["long_term_actions"]) == 1


def test_repeated_resolution_execution_stable_output(monkeypatch):
    fake_out = ResolutionOutput(
        short_term_actions=[{"action": "Increase database connection pool size", "reason": "R1", "priority": "HIGH"}],
        long_term_actions=[{"action": "Configure a higher maximum database connection pool size", "reason": "R2", "priority": "HIGH"}],
        limitations=[],
    )
    monkeypatch.setattr(resolution, "invoke_structured", lambda *a, **kw: fake_out)
    r1 = resolution.run_resolution({"initial_analysis": {}, "investigation_findings": {}, "evidence_validation": {}})
    r2 = resolution.run_resolution({"initial_analysis": {}, "investigation_findings": {}, "evidence_validation": {}})
    assert r1 == r2 and len(r1["short_term_actions"]) == 1 and len(r1["long_term_actions"]) == 0
