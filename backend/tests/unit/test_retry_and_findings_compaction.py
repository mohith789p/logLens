from copy import deepcopy
import json
import pytest

from app.agents import investigation as inv_mod, llm as llm_mod
from app.core import config
from app.schemas.agents import AnalysisOutput, InvestigationOutput, ResolutionOutput
from app.workflows.investigation import build_investigation_graph
from app.workflows.nodes import investigation_node, retrieve_evidence_node
from app.workflows.routing import MAX_RETRIEVAL_RETRIES


def _rec(sf: str, ln: int, sev: str = "INFO", svc: str = "svc", raw: str | None = None) -> dict:
    return {
        "source_file": sf,
        "line_number": ln,
        "timestamp": f"2026-12-18T10:00:{ln:02d}",
        "severity": sev,
        "service": svc,
        "request_id": None,
        "raw": raw or f"{sev} {svc} line {ln}",
    }


def test_presented_evidence_tracked_only_when_included_and_not_omitted(monkeypatch):
    monkeypatch.setattr(config, "settings", config.Settings(investigation_evidence_budget=2, max_llm_payload_chars=20000))
    state = {
        "log_statistics": {"total_entries": 4},
        "event_groups": [],
        "selected_evidence": [_rec("a.log", 1, "ERROR"), _rec("b.log", 2, "ERROR"), _rec("c.log", 3, "INFO"), _rec("d.log", 4, "INFO")],
        "initial_analysis": {},
        "presented_evidence_keys": [],
        "retrieved_evidence": [],
        "newly_retrieved_evidence": [],
        "investigation_findings": {},
        "retry_count": 0,
    }
    payload, meta = inv_mod.build_investigation_payload(state)
    assert len(payload["selected_evidence"]) == 2
    assert len(meta["sent_keys"]) == 2
    assert ("c.log", 3) not in meta["sent_keys"] and ("d.log", 4) not in meta["sent_keys"]


def test_three_investigation_attempts_avoid_repeated_raw_evidence(monkeypatch):
    monkeypatch.setattr(config, "settings", config.Settings(investigation_evidence_budget=4, max_llm_payload_chars=20000))
    all_records = (
        [_rec("api.log", i, "ERROR" if i == 1 else "INFO", "api", f"api raw {i}") for i in range(1, 5)]
        + [_rec("db.log", i, "ERROR", "db", f"db raw {i}") for i in range(1, 4)]
        + [_rec("worker.log", i, "WARNING", "worker", f"worker raw {i}") for i in range(1, 4)]
    )
    captured_payloads: list[dict] = []

    class _FakeChain:
        def __init__(self, outs):
            self.outs = outs
            self.i = 0

        def invoke(self, messages):
            captured_payloads.append(json.loads(messages[1].content))
            out = self.outs[self.i]
            self.i += 1
            return out

    chain = _FakeChain([
        InvestigationOutput(summary="a1", evidence_sufficient=False, evidence_requests=[{"target": "db", "reason": "need db"}]),
        InvestigationOutput(summary="a2", evidence_sufficient=False, evidence_requests=[{"target": "worker", "reason": "need worker"}]),
        InvestigationOutput(summary="a3", evidence_sufficient=True),
    ])
    monkeypatch.setattr(llm_mod, "get_llm", lambda model=None: type("L", (), {"with_structured_output": lambda self, *a, **kw: chain})())

    state: dict = {
        "investigation_id": "inv-multi",
        "all_records": all_records,
        "log_statistics": {"total_entries": len(all_records)},
        "event_groups": [],
        "selected_evidence": all_records[:4],
        "initial_analysis": {"affected_services": ["api"]},
        "investigation_findings": {},
        "evidence_requests": [],
        "retrieved_evidence": [],
        "newly_retrieved_evidence": [],
        "presented_evidence_keys": [],
        "retry_count": 0,
        "audit_enabled": False,
    }
    # Attempt 1: original evidence
    state.update(investigation_node(state))
    assert len(state["presented_evidence_keys"]) == 4
    seen_1 = {(r["source_file"], r["line_number"]) for r in captured_payloads[0]["selected_evidence"]}
    assert len(seen_1) == 4

    # Retrieval 1 + Attempt 2
    state.update(retrieve_evidence_node(state))
    state.update(investigation_node(state))
    p2_keys = {(r["source_file"], r["line_number"]) for r in (captured_payloads[1].get("selected_evidence", []) + captured_payloads[1].get("retrieved_evidence", []))}
    assert p2_keys.isdisjoint(seen_1)
    assert all(("db.log", i) in p2_keys for i in (1, 2, 3))
    assert captured_payloads[1]["presented_evidence_refs"]

    # Retrieval 2 + Attempt 3
    state.update(retrieve_evidence_node(state))
    state.update(investigation_node(state))
    p3_keys = {(r["source_file"], r["line_number"]) for r in (captured_payloads[2].get("selected_evidence", []) + captured_payloads[2].get("retrieved_evidence", []))}
    assert p3_keys.isdisjoint(seen_1 | p2_keys)
    assert all(("worker.log", i) in p3_keys for i in (1, 2, 3))
    assert len(state["selected_evidence"]) == 4  # original state intact


def test_compact_previous_findings_preserves_semantics_without_raw_bloat():
    full = {
        "summary": "Initial summary",
        "evidence_sufficient": False,
        "findings": [{
            "hypothesis": "Pool exhaustion",
            "status": "probable",
            "explanation": "Connections timed out",
            "supporting_evidence": [{"source_file": "db.log", "line_number": 1, "raw": "X" * 300}],
        }],
        "immediate_mechanism": {
            "description": "Timeout",
            "evidence_directness": "direct",
            "temporal_consistent": True,
            "supporting_evidence": [{"source_file": "db.log", "line_number": 1, "raw": "Y" * 300}],
            "contradictory_evidence": [{"source_file": "api.log", "line_number": 2, "raw": "Z" * 300}],
            "alternative_explanations": ["Network blip"],
            "missing_evidence": ["Worker logs"],
            "reasoning": "Observed in db.log",
        },
        "evidence_requests": [{"target": "worker", "keywords": ["timeout"], "request_id": None, "reason": "Check worker"}],
        "limitations": ["Partial logs"],
    }
    snap = deepcopy(full)
    compact = inv_mod.compact_previous_findings(full)
    assert full == snap  # never mutated
    assert compact["findings"][0]["status"] == "probable"
    assert compact["findings"][0]["supporting_refs"] == ["db.log:1"]
    assert compact["immediate_mechanism"]["contradictory_refs"] == ["api.log:2"]
    assert compact["immediate_mechanism"]["missing_evidence"] == ["Worker logs"]
    assert compact["limitations"] == ["Partial logs"]
    assert "raw" not in json.dumps(compact)


def _base_graph_state(all_records: list[dict], selected: list[dict]) -> dict:
    return {
        "investigation_id": "inv-graph-test",
        "all_records": all_records,
        "log_statistics": {"total_entries": len(all_records), "error_count": 2},
        "event_groups": [
            {
                "service": "api",
                "severity": "ERROR",
                "pattern": "api timeout",
                "occurrences": 1,
                "first_seen": "2026-12-18T10:00:01",
                "last_seen": "2026-12-18T10:00:01",
                "references": [{"source_file": "api.log", "line_number": 1}],
            }
        ],
        "selected_evidence": selected,
        "initial_analysis": {},
        "investigation_findings": {},
        "recommendations": {},
        "evidence_requests": [],
        "retrieved_evidence": [],
        "newly_retrieved_evidence": [],
        "presented_evidence_keys": [],
        "retry_count": 0,
        "evidence_validation": {},
        "evidence_status": "",
        "final_report": {},
        "audit_enabled": False,
    }


def test_langgraph_three_attempt_flow_and_compact_context(monkeypatch):
    monkeypatch.setattr(config, "settings", config.Settings(investigation_evidence_budget=3, max_llm_payload_chars=20000))
    all_records = (
        [_rec("api.log", i, "ERROR" if i == 1 else "INFO", "api", f"api err {i}") for i in range(1, 4)]
        + [_rec("db.log", i, "ERROR", "db", f"db pool timeout {i}") for i in range(1, 3)]
        + [_rec("worker.log", i, "WARNING", "worker", f"worker retry {i}") for i in range(1, 3)]
    )
    inv_payloads: list[dict] = []

    class _DispatchLlm:
        def __init__(self, schema):
            self.schema = schema

        def with_structured_output(self, schema, **_kwargs):
            self.schema = schema
            return self

        def invoke(self, messages):
            if self.schema is AnalysisOutput:
                return AnalysisOutput(incident_category="db_timeout", severity="HIGH", affected_services=["api"], investigation_targets=["db"])
            if self.schema is ResolutionOutput:
                return ResolutionOutput(short_term_actions=[{"action": "Increase pool", "reason": "Exhausted", "priority": "HIGH"}])
            payload = json.loads(messages[1].content)
            inv_payloads.append(payload)
            idx = len(inv_payloads)
            if idx == 1:
                return InvestigationOutput(
                    summary="API failed; need db logs",
                    evidence_sufficient=False,
                    findings=[{"hypothesis": "DB timeout", "status": "probable", "explanation": "API waited on DB", "supporting_evidence": [{"source_file": "api.log", "line_number": 1, "raw": "api err 1"}]}],
                    evidence_requests=[{"target": "db", "reason": "Check DB pool"}],
                )
            if idx == 2:
                return InvestigationOutput(
                    summary="DB pool exhausted; check worker",
                    evidence_sufficient=False,
                    findings=[{"hypothesis": "Worker saturation", "status": "probable", "explanation": "Pool exhausted by worker", "supporting_evidence": [{"source_file": "db.log", "line_number": 1, "raw": "db pool timeout 1"}]}],
                    evidence_requests=[{"target": "worker", "reason": "Check worker retries"}],
                )
            return InvestigationOutput(
                summary="Confirmed DB pool exhaustion from worker retries",
                evidence_sufficient=True,
                findings=[{"hypothesis": "Worker retries exhausted DB pool", "status": "confirmed", "explanation": "Correlated across api, db, worker", "supporting_evidence": [{"source_file": "worker.log", "line_number": 1, "raw": "worker retry 1"}]}],
            )

    monkeypatch.setattr(llm_mod, "get_llm", lambda model=None: _DispatchLlm(None))
    result = build_investigation_graph().invoke(_base_graph_state(all_records, all_records[:3]))

    assert len(inv_payloads) == 3
    assert result["retry_count"] == 2
    assert result["evidence_status"] == "sufficient"
    assert result["final_report"]["summary"] == "Confirmed DB pool exhaustion from worker retries"

    # Compact previous context is present on attempts 2 & 3 without raw log bloat
    assert "previous_findings" not in inv_payloads[0]
    assert inv_payloads[1]["previous_findings"]["findings"][0]["supporting_refs"] == ["api.log:1"]
    assert inv_payloads[2]["previous_findings"]["findings"][0]["supporting_refs"] == ["db.log:1"]
    assert inv_payloads[1]["presented_evidence_refs"]
    assert inv_payloads[2]["presented_evidence_refs"]


def test_langgraph_enforces_max_retrieval_retries_without_infinite_loop(monkeypatch):
    monkeypatch.setattr(config, "settings", config.Settings(investigation_evidence_budget=3, max_llm_payload_chars=20000))
    all_records = [_rec("api.log", i, "ERROR", "api", f"api err {i}") for i in range(1, 5)]
    inv_calls = 0

    class _AlwaysInsufficientLlm:
        def __init__(self):
            self.schema = None

        def with_structured_output(self, schema, **_kwargs):
            self.schema = schema
            return self

        def invoke(self, _messages):
            nonlocal inv_calls
            if self.schema is AnalysisOutput:
                return AnalysisOutput(incident_category="loop_test", severity="HIGH")
            if self.schema is ResolutionOutput:
                return ResolutionOutput()
            inv_calls += 1
            return InvestigationOutput(
                summary="Still need more evidence",
                evidence_sufficient=False,
                evidence_requests=[{"target": "api", "reason": "always more"}],
            )

    monkeypatch.setattr(llm_mod, "get_llm", lambda model=None: _AlwaysInsufficientLlm())
    result = build_investigation_graph().invoke(_base_graph_state(all_records, all_records[:2]))

    assert result["retry_count"] == MAX_RETRIEVAL_RETRIES
    assert inv_calls == MAX_RETRIEVAL_RETRIES + 1
    assert "Evidence remained insufficient when retry limit was reached." in result["final_report"]["limitations"]


def test_presented_evidence_keys_not_updated_on_provider_failure(monkeypatch):
    class _FailError(Exception):
        status_code = 413

    class _FailChain:
        def invoke(self, _messages):
            raise _FailError("HTTP 413")

    monkeypatch.setattr(llm_mod, "get_llm", lambda model=None: type("L", (), {"with_structured_output": lambda self, *a, **kw: _FailChain()})())
    state = _base_graph_state([_rec("api.log", 1, "ERROR", "api")], [_rec("api.log", 1, "ERROR", "api")])
    with pytest.raises(_FailError):
        inv_mod.run_investigation(state)
    assert state["presented_evidence_keys"] == []
