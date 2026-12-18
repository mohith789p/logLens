from copy import deepcopy
import json
import logging
import pytest
from pydantic import BaseModel

from app.agents import llm as llm_mod
from app.agents.analysis import build_analysis_payload
from app.agents.investigation import build_investigation_payload
from app.core import config
from app.workflows.nodes import retrieve_evidence_node, validate_evidence_node


class _DummyOut(BaseModel):
    ok: bool


class _FakeHttpError(Exception):
    def __init__(self, status_code: int):
        super().__init__(f"HTTP {status_code}")
        self.status_code = status_code


class _FakeChain:
    def __init__(self, outcomes: list):
        self.outcomes = outcomes
        self.calls = 0

    def invoke(self, _messages):
        self.calls += 1
        out = self.outcomes[self.calls - 1]
        if isinstance(out, Exception):
            raise out
        return out


class _FakeLlm:
    def __init__(self, chain: _FakeChain):
        self.chain = chain

    def with_structured_output(self, _schema, **_kwargs):
        return self.chain


def test_llm_retry_on_429_and_no_retry_on_404(monkeypatch):
    monkeypatch.setattr(llm_mod.time, "sleep", lambda _: None)

    c1 = _FakeChain([_FakeHttpError(429), _DummyOut(ok=True)])
    monkeypatch.setattr(llm_mod, "get_llm", lambda model=None: _FakeLlm(c1))
    assert llm_mod.invoke_structured(_DummyOut, "sys", {"a": 1}, max_retries=2).ok is True
    assert c1.calls == 2

    c2 = _FakeChain([_FakeHttpError(404), _DummyOut(ok=True)])
    monkeypatch.setattr(llm_mod, "get_llm", lambda model=None: _FakeLlm(c2))
    with pytest.raises(_FakeHttpError):
        llm_mod.invoke_structured(_DummyOut, "sys", {"a": 1}, max_retries=2)
    assert c2.calls == 1


def test_retry_retrieved_evidence_not_starved(monkeypatch):
    monkeypatch.setattr(config, "settings", config.Settings(investigation_evidence_budget=15))
    all_records = [
        {"source_file": "database-service.log", "line_number": i, "timestamp": f"2026-12-16T10:07:{i:02d}", "severity": "INFO", "service": "database-service", "request_id": None, "raw": f"db {i}"}
        for i in range(1, 16)
    ] + [
        {"source_file": "payment-service.log", "line_number": i, "timestamp": f"2026-12-16T10:08:{i:02d}", "severity": "ERROR", "service": "payment-service", "request_id": f"PAY-{1000+i}", "raw": f"pay err {i}"}
        for i in range(1, 6)
    ]
    state = {
        "investigation_id": "inv-1", "all_records": all_records, "log_statistics": {}, "event_groups": [],
        "selected_evidence": all_records[:2], "initial_analysis": {}, "investigation_findings": {},
        "evidence_requests": [{"target": "database-service"}], "retrieved_evidence": [],
        "newly_retrieved_evidence": [], "retry_count": 0,
    }
    state.update(retrieve_evidence_node(state))
    assert len(state["retrieved_evidence"]) == 15

    state["evidence_requests"] = [{"target": "payment-service"}]
    state.update(retrieve_evidence_node(state))
    assert len(state["retrieved_evidence"]) == 20 and len(state["newly_retrieved_evidence"]) == 5

    payload, _ = build_investigation_payload(state)
    refs = {(r["source_file"], r["line_number"]) for r in payload["retrieved_evidence"]}
    assert all(("payment-service.log", i) in refs for i in range(1, 6))
    assert any(sf == "database-service.log" for sf, _ in refs)


def test_validate_evidence_node_immutability():
    rec = {"source_file": "payment-service.log", "line_number": 10, "raw": "ERROR payment-service DB failed"}
    state = {
        "investigation_id": "inv-1", "all_records": [rec], "evidence_status": "sufficient",
        "log_statistics": {"total_entries": 1},
        "investigation_findings": {
            "summary": "DB failed",
            "findings": [{
                "hypothesis": "Pool", "status": "confirmed", "explanation": "ok",
                "supporting_evidence": [
                    {"source_file": "payment-service.log", "line_number": 10, "raw": "DB failed"},
                    {"source_file": "fake.log", "line_number": 99, "raw": "bad"},
                ],
            }],
        },
    }
    snap = deepcopy(state)
    res = validate_evidence_node(state)
    assert state == snap
    assert len(res["investigation_findings"]["findings"][0]["supporting_evidence"]) == 1
    assert res["evidence_validation"]["invalid_citations"] == ["fake.log:99"]


def test_payload_dedup_and_retry_field_omission(monkeypatch):
    monkeypatch.setattr(config, "settings", config.Settings(investigation_evidence_budget=10, max_llm_payload_chars=20000))
    state = {
        "log_statistics": {
            "total_entries": 2,
            "file_metadata": {"a.log": {"detected_format": "plain_text", "parsed_records": 2, "partial_records": 0, "unparsed_records": 0, "confidence": 1.0, "ambiguous": False}},
            "evidence_selection": {"total_available": 2, "selected_count": 2},
        },
        "event_groups": [
            {"service": "svc-a", "severity": "ERROR", "pattern": "err", "occurrences": 2, "first_seen": "t1", "last_seen": "t2", "references": [{"source_file": "a.log", "line_number": i} for i in range(1, 5)]}
        ],
        "selected_evidence": [
            {"source_file": "a.log", "line_number": 1, "timestamp": "t1", "severity": "ERROR", "service": "svc-a", "request_id": None, "raw": "err 1"}
        ],
        "initial_analysis": {"incident_category": "cat", "severity": "HIGH", "affected_services": ["svc-a"], "investigation_targets": []},
        "retrieved_evidence": [],
        "newly_retrieved_evidence": [],
        "investigation_findings": {},
        "retry_count": 0,
    }
    apayload, _ = build_analysis_payload(state)
    assert "file_metadata" not in apayload["log_statistics"]
    assert "evidence_selection" not in apayload["log_statistics"]
    assert "parser_quality" in apayload["log_statistics"]

    ipayload, _ = build_investigation_payload(state)
    assert "file_metadata" not in ipayload["log_statistics"]
    assert "evidence_selection" not in ipayload["log_statistics"]
    assert "parser_quality" in ipayload["log_statistics"]
    assert "retrieved_evidence" not in ipayload
    assert "newly_retrieved_keys" not in ipayload
    assert "previous_findings" not in ipayload

    # When retry has meaningful data, retain retry fields
    state["retry_count"] = 1
    state["retrieved_evidence"] = [{"source_file": "b.log", "line_number": 2, "timestamp": "t2", "severity": "WARNING", "service": "svc-b", "request_id": None, "raw": "warn 2"}]
    state["newly_retrieved_evidence"] = state["retrieved_evidence"]
    state["investigation_findings"] = {"summary": "prev", "evidence_sufficient": False}
    ipayload_retry, _ = build_investigation_payload(state)
    assert len(ipayload_retry["retrieved_evidence"]) == 1
    assert ipayload_retry["newly_retrieved_keys"] == [{"source_file": "b.log", "line_number": 2}]
    assert ipayload_retry["previous_findings"] == {"summary": "prev", "evidence_sufficient": False, "findings": []}


def test_combined_budget_enforced_and_no_duplicates(monkeypatch):
    monkeypatch.setattr(config, "settings", config.Settings(investigation_evidence_budget=10, max_llm_payload_chars=20000))
    selected = [
        {"source_file": "svc-a.log", "line_number": i, "timestamp": f"t{i}", "severity": "INFO", "service": "svc-a", "request_id": None, "raw": f"info {i}"}
        for i in range(1, 9)
    ] + [
        {"source_file": "svc-c.log", "line_number": 1, "timestamp": "t9", "severity": "ERROR", "service": "svc-c", "request_id": None, "raw": "contradictory err"}
    ]
    retrieved = [
        {"source_file": "svc-a.log", "line_number": 1, "timestamp": "t1", "severity": "INFO", "service": "svc-a", "request_id": None, "raw": "info 1"},
        {"source_file": "svc-b.log", "line_number": 1, "timestamp": "t10", "severity": "ERROR", "service": "svc-b", "request_id": None, "raw": "new err 1"},
        {"source_file": "svc-b.log", "line_number": 2, "timestamp": "t11", "severity": "ERROR", "service": "svc-b", "request_id": None, "raw": "new err 2"},
        {"source_file": "svc-b.log", "line_number": 3, "timestamp": "t12", "severity": "INFO", "service": "svc-b", "request_id": None, "raw": "new info 3"},
    ]
    state = {
        "log_statistics": {"total_entries": 12},
        "event_groups": [],
        "selected_evidence": selected,
        "retrieved_evidence": retrieved,
        "newly_retrieved_evidence": retrieved[1:],
        "initial_analysis": {"affected_services": ["svc-a"], "investigation_targets": ["svc-b"]},
        "investigation_findings": {"summary": "retry"},
        "retry_count": 1,
    }
    payload, meta = build_investigation_payload(state)
    sel = payload.get("selected_evidence", [])
    ret = payload.get("retrieved_evidence", [])
    assert len(sel) + len(ret) <= 10
    all_keys = [(r["source_file"], r["line_number"]) for r in sel + ret]
    assert len(all_keys) == len(set(all_keys))
    assert all(("svc-b.log", ln) in all_keys for ln in (1, 2, 3))
    assert ("svc-c.log", 1) in all_keys
    assert meta["total_evidence_sent"] == len(all_keys)


def test_payload_guard_compacts_and_fails_before_provider(monkeypatch):
    monkeypatch.setattr(config, "settings", config.Settings(max_llm_payload_chars=1800))
    big_payload = {
        "log_statistics": {"total_entries": 50, "parser_quality": {"a.log": {"format": "plain_text", "parsed": 50}}, "time_error_frequency": {"2026-12-18T00:00": 5}},
        "event_groups": [
            {"service": f"svc-{i}", "severity": "INFO", "pattern": "P" * 150, "occurrences": 1, "first_seen": "t1", "last_seen": "t2", "sample_refs": [f"a.log:{i}"]}
            for i in range(10)
        ],
        "selected_evidence": [
            {"source_file": "a.log", "line_number": i, "timestamp": "t1", "severity": "ERROR" if i == 0 else "INFO", "service": f"svc-{i}", "request_id": None, "raw": "R" * 200}
            for i in range(6)
        ],
        "evidence_selection_metadata": {"total_available": 6},
    }
    fitted, info = llm_mod.enforce_payload_budget(big_payload, "sys", _DummyOut, max_payload_chars=1800, protect_keys={("a.log", 0)})
    assert info["passed"] is True
    assert info["compacted"] is True
    assert info["omission_reason"] is not None
    assert json.loads(json.dumps(fitted))["selected_evidence"][0]["line_number"] == 0

    # Still oversized after compaction -> must fail before calling provider
    chain = _FakeChain([_DummyOut(ok=True)])
    monkeypatch.setattr(llm_mod, "get_llm", lambda model=None: _FakeLlm(chain))
    with pytest.raises(llm_mod.PayloadTooLargeError):
        llm_mod.invoke_structured(_DummyOut, "sys", {"huge": "X" * 2000}, agent_name="Investigation Agent")
    assert chain.calls == 0


def test_http_413_not_retried_and_secret_sanitized(monkeypatch, caplog):
    monkeypatch.setattr(llm_mod.time, "sleep", lambda _: None)
    err = _FakeHttpError(413)
    err.args = ("Request too large with gsk_secretkey12345678",)
    chain = _FakeChain([err])
    monkeypatch.setattr(llm_mod, "get_llm", lambda model=None: _FakeLlm(chain))
    with caplog.at_level(logging.ERROR):
        with pytest.raises(_FakeHttpError):
            llm_mod.invoke_structured(_DummyOut, "sys", {"a": 1}, max_retries=3, agent_name="Investigation Agent")
    assert chain.calls == 1
    assert "status_code=413" in caplog.text
    assert "gsk_secretkey12345678" not in caplog.text
