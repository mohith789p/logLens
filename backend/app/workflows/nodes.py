from datetime import datetime, timezone
import logging

from app.agents.analysis import run_analysis
from app.agents.investigation import run_investigation
from app.agents.resolution import run_resolution
from app.core import config
from app.workflows.audit_hooks import audit_retrieval_cycle, audit_validation, run_audited_agent
from app.workflows.confidence import build_confidence_assessments
from app.workflows.state import InvestigationState
from app.log_processing.retrieval import retrieve_evidence

logger = logging.getLogger(__name__)


def analysis_node(state: InvestigationState) -> dict:
    return {"initial_analysis": run_audited_agent(state, "analysis", config.settings.llm_analysis_model, run_analysis)}


def investigation_node(state: InvestigationState) -> dict:
    attempt = state.get("retry_count", 0) + 1
    output = run_audited_agent(
        state, "investigation", config.settings.llm_investigation_model, run_investigation, attempt=attempt
    )
    status = "sufficient" if output.get("evidence_sufficient") else "insufficient"
    return {
        "investigation_findings": output,
        "evidence_requests": list(output.get("evidence_requests", [])),
        "evidence_status": status,
        "presented_evidence_keys": list(state.get("presented_evidence_keys", [])),
    }


def retrieve_evidence_node(state: InvestigationState) -> dict:
    existing = list(state.get("retrieved_evidence", []))
    seen = {(r["source_file"], r["line_number"]) for r in existing}
    new_hits: list[dict] = []
    attempt = state.get("retry_count", 0) + 1
    inv_id = state.get("investigation_id", "unknown")

    all_hits: list[dict] = []
    for req in state.get("evidence_requests", []):
        hits = retrieve_evidence(state["all_records"], req)
        all_hits.extend(hits)
        logger.info(
            "Retrieval cycle: investigation_id=%s attempt=%d target=%s source_file=%s time_range=%s matched_returned=%d",
            inv_id, attempt, req.get("target", "all"), req.get("source_file", "*"), req.get("time_range"), len(hits),
        )
        for hit in hits:
            key = (hit["source_file"], hit["line_number"])
            if key not in seen:
                seen.add(key)
                existing.append(hit)
                new_hits.append(hit)

    audit_retrieval_cycle(state, attempt, state.get("evidence_requests", []), all_hits, new_hits)
    return {"retrieved_evidence": existing, "newly_retrieved_evidence": new_hits, "retry_count": attempt}


def _verify_citations(items: list[dict], index: dict, invalid_refs: list[str]) -> list[dict]:
    verified: list[dict] = []
    for ev in items:
        key = (ev.get("source_file"), ev.get("line_number"))
        rec = index.get(key)
        if not rec or (ev.get("raw") and ev["raw"] not in rec["raw"]):
            invalid_refs.append(f"{key[0]}:{key[1]}")
        else:
            verified.append(dict(rec))
    return verified


def _verify_claim(claim: dict | None, index: dict, invalid_refs: list[str]) -> dict | None:
    if not claim:
        return None
    return {
        **claim,
        "supporting_evidence": _verify_citations(claim.get("supporting_evidence", []), index, invalid_refs),
        "contradictory_evidence": _verify_citations(claim.get("contradictory_evidence", []), index, invalid_refs),
    }


def validate_evidence_node(state: InvestigationState) -> dict:
    index = {(r["source_file"], r["line_number"]): r for r in state["all_records"]}
    findings_data = state.get("investigation_findings", {})
    invalid_refs: list[str] = []
    updated_findings: list[dict] = []

    for finding in findings_data.get("findings", []):
        verified_items = _verify_citations(finding.get("supporting_evidence", []), index, invalid_refs)
        updated_findings.append({**finding, "supporting_evidence": verified_items})

    verified_count = sum(len(f["supporting_evidence"]) for f in updated_findings)
    updated_investigation_findings = {
        **findings_data,
        "findings": updated_findings,
        "immediate_mechanism": _verify_claim(findings_data.get("immediate_mechanism"), index, invalid_refs),
        "underlying_cause": _verify_claim(findings_data.get("underlying_cause"), index, invalid_refs),
    }

    limitations = list(findings_data.get("limitations", []))
    if invalid_refs:
        limitations.append(f"Unverified citations removed: {', '.join(invalid_refs)}")
    if state.get("evidence_status") == "insufficient":
        limitations.append("Evidence remained insufficient when retry limit was reached.")

    validation = {
        "verified_citations": verified_count,
        "invalid_citations": invalid_refs,
        "is_valid": len(invalid_refs) == 0,
        "limitations": limitations,
    }
    audit_validation(state, validation)
    return {"investigation_findings": updated_investigation_findings, "evidence_validation": validation}


def resolution_node(state: InvestigationState) -> dict:
    return {"recommendations": run_audited_agent(state, "resolution", config.settings.llm_resolution_model, run_resolution)}


def build_report_node(state: InvestigationState) -> dict:
    analysis = state.get("initial_analysis", {})
    findings_data = state.get("investigation_findings", {})
    validation = state.get("evidence_validation", {})
    recs = state.get("recommendations", {})
    limitations = list(dict.fromkeys(validation.get("limitations", []) + recs.get("limitations", [])))
    imm_assessment, und_assessment, confidence = build_confidence_assessments(
        findings_data, state.get("evidence_status", ""), validation
    )

    return {
        "final_report": {
            "investigation_id": state["investigation_id"],
            "summary": findings_data.get("summary", ""),
            "incident_category": analysis.get("incident_category", "Unknown"),
            "severity": analysis.get("severity", "MEDIUM"),
            "affected_services": analysis.get("affected_services", []),
            "initial_observations": analysis.get("initial_observations", []),
            "root_cause_findings": findings_data.get("findings", []),
            "confidence": confidence,
            "immediate_mechanism_assessment": imm_assessment,
            "underlying_cause_assessment": und_assessment,
            "limitations": limitations,
            "short_term_actions": recs.get("short_term_actions", []),
            "long_term_actions": recs.get("long_term_actions", []),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
    }
