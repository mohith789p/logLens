"""Graph-node audit helpers for incremental persistence of agent, retrieval, and validation events."""

from datetime import datetime, timezone
import time
from typing import Any, Callable

from app.core import config
from app.services.audit_service import record_audit_event


def run_audited_agent(
    state: dict[str, Any],
    agent_name: str,
    model_name: str,
    fn: Callable[[dict], dict],
    *,
    attempt: int = 1,
) -> dict:
    t0 = time.monotonic()
    started_at = datetime.now(timezone.utc).isoformat()
    out = fn(state)
    if state.get("audit_enabled"):
        refs = [
            f"{r.get('source_file')}:{r.get('line_number')}"
            for r in (state.get("selected_evidence") or [])[:10]
        ]
        summary = {
            k: out.get(k)
            for k in ("incident_category", "severity", "evidence_sufficient", "summary")
            if k in out
        }
        record_audit_event(
            state["investigation_id"],
            "agent_execution",
            agent_name,
            {
                "agent": agent_name,
                "attempt": attempt,
                "model": model_name,
                "started_at": started_at,
                "completed_at": datetime.now(timezone.utc).isoformat(),
                "duration_ms": int((time.monotonic() - t0) * 1000),
                "status": "succeeded",
                "evidence_refs": refs,
                "result_summary": summary,
            },
            event_key=f"agent_{agent_name}_{attempt}",
        )
    return out


def audit_retrieval_cycle(
    state: dict[str, Any],
    attempt: int,
    requests: list[dict],
    returned_hits: list[dict],
    new_hits: list[dict],
) -> None:
    if not state.get("audit_enabled"):
        return
    record_audit_event(
        state["investigation_id"],
        "retrieval_cycle",
        "retrieve",
        {
            "cycle": attempt,
            "retry_number": attempt,
            "requests": [
                {"target": r.get("target"), "request_id": r.get("request_id"), "keywords": r.get("keywords")}
                for r in requests
            ],
            "returned_count": len(returned_hits),
            "newly_retrieved_count": len(new_hits),
            "duplicate_count": max(0, len(returned_hits) - len(new_hits)),
            "returned_refs": [f"{h['source_file']}:{h['line_number']}" for h in returned_hits[:25]],
            "outcome": "new_evidence" if new_hits else "no_new_evidence",
        },
        event_key=f"retrieval_{attempt}",
    )


def audit_validation(state: dict[str, Any], validation: dict[str, Any]) -> None:
    if not state.get("audit_enabled"):
        return
    record_audit_event(
        state["investigation_id"],
        "evidence_validation",
        "validate",
        {
            "verified_citations": validation.get("verified_citations", 0),
            "invalid_citation_count": len(validation.get("invalid_citations", [])),
            "invalid_citations": validation.get("invalid_citations", []),
            "is_valid": validation.get("is_valid", True),
        },
        event_key="evidence_validation",
    )
