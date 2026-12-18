import logging
import time

from app.agents.compaction import compact_groups, compact_log_statistics, format_sample_ref
from app.agents.evidence_selector import record_key, select_investigation_evidence
from app.agents.llm import invoke_structured
from app.agents.payload_guard import enforce_payload_budget
from app.core import config
from app.schemas.agents import InvestigationOutput

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "You are the Investigation Agent (Agent 2) for LogLens. "
    "Examine initial analysis, log statistics, event groups, and retrieved evidence. "
    "Correlate events across services and time. Cite exact source_file, line_number, "
    "and raw line for every claim. Distinguish immediate_mechanism (the failure "
    "mechanism directly observed in logs) from underlying_cause (why that mechanism "
    "occurred). For each, specify evidence_directness (direct/indirect/none), "
    "temporal_consistent, supporting_evidence, contradictory_evidence, "
    "alternative_explanations, missing_evidence, and reasoning. If logs do not "
    "establish the underlying cause, leave underlying_cause.description empty or "
    "state UNKNOWN with evidence_directness='none' and list missing_evidence. "
    "If evidence is insufficient to investigate, set evidence_sufficient=false and "
    "provide structured evidence_requests. Never invent evidence or force a root cause. "
    "Return a valid structured JSON response matching the InvestigationOutput schema: "
    "include all required fields (summary, evidence_sufficient) with their exact types, "
    "use only permitted enum values (status: confirmed/probable/inconclusive; "
    "evidence_directness: direct/indirect/none), use null or empty values only where the schema allows, "
    "and output no Markdown fences or additional prose outside the structured response."
)


def _compact_claim(claim: dict | None, max_refs: int = 4) -> dict | None:
    if not isinstance(claim, dict) or not claim:
        return None
    return {
        "description": (claim.get("description") or "")[:240],
        "evidence_directness": claim.get("evidence_directness", "none"),
        "temporal_consistent": claim.get("temporal_consistent", True),
        "supporting_refs": [format_sample_ref(r) for r in (claim.get("supporting_evidence") or [])[:max_refs]],
        "contradictory_refs": [format_sample_ref(r) for r in (claim.get("contradictory_evidence") or [])],
        "alternative_explanations": list((claim.get("alternative_explanations") or [])[:3]),
        "missing_evidence": list(claim.get("missing_evidence") or []),
        "reasoning": (claim.get("reasoning") or "")[:200],
    }


def compact_previous_findings(findings: dict | None, max_findings: int = 5, max_refs: int = 4) -> dict:
    """Return a bounded, non-mutating summary of prior findings using compact evidence refs."""
    if not isinstance(findings, dict) or not findings:
        return {}
    compact_items = [
        {
            "hypothesis": (f.get("hypothesis") or "")[:200],
            "status": f.get("status"),
            "explanation": (f.get("explanation") or "")[:240],
            "supporting_refs": [format_sample_ref(r) for r in (f.get("supporting_evidence") or [])[:max_refs]],
        }
        for f in (findings.get("findings") or [])[:max_findings]
    ]
    out: dict = {
        "summary": (findings.get("summary") or "")[:300],
        "evidence_sufficient": findings.get("evidence_sufficient"),
        "findings": compact_items,
    }
    if findings.get("immediate_mechanism"):
        out["immediate_mechanism"] = _compact_claim(findings.get("immediate_mechanism"), max_refs=max_refs)
    if findings.get("underlying_cause"):
        out["underlying_cause"] = _compact_claim(findings.get("underlying_cause"), max_refs=max_refs)
    if findings.get("evidence_requests"):
        out["examined_targets"] = [
            {"target": r.get("target"), "request_id": r.get("request_id"), "keywords": r.get("keywords"), "reason": (r.get("reason") or "")[:120]}
            for r in (findings.get("evidence_requests") or [])[:5]
        ]
    if findings.get("limitations"):
        out["limitations"] = list((findings.get("limitations") or [])[:5])
    return out


def build_investigation_payload(state: dict) -> tuple[dict, dict]:
    budget = config.settings.investigation_evidence_budget
    new_items = state.get("newly_retrieved_evidence", [])
    presented_keys = {tuple(k) for k in (state.get("presented_evidence_keys") or [])}
    new_keys = {record_key(r) for r in new_items if record_key(r) not in presented_keys}

    compacted_selected, compacted_retrieved, presented_refs, combined_stats = select_investigation_evidence(
        state["selected_evidence"], state.get("retrieved_evidence", []), new_items,
        state.get("initial_analysis"), presented_keys, budget,
    )
    compacted_groups = compact_groups(state["event_groups"], limit=config.settings.investigation_group_budget)

    payload: dict = {
        "initial_analysis": state.get("initial_analysis"),
        "log_statistics": compact_log_statistics(state.get("log_statistics")),
        "event_groups": compacted_groups,
        "evidence_selection_metadata": combined_stats,
        "retry_count": state.get("retry_count", 0),
    }
    if compacted_selected:
        payload["selected_evidence"] = compacted_selected
    if compacted_retrieved:
        payload["retrieved_evidence"] = compacted_retrieved
    if presented_refs:
        payload["presented_evidence_refs"] = presented_refs
    if new_keys:
        payload["newly_retrieved_keys"] = [{"source_file": sf, "line_number": ln} for sf, ln in sorted(new_keys)]
    compact_prev = compact_previous_findings(state.get("investigation_findings"))
    if compact_prev:
        payload["previous_findings"] = compact_prev

    fitted, guard_info = enforce_payload_budget(payload, SYSTEM_PROMPT, InvestigationOutput, protect_keys=new_keys)
    sent_items = (fitted.get("selected_evidence") or []) + (fitted.get("retrieved_evidence") or [])
    sent_keys = {record_key(r) for r in sent_items}
    sel_sent, ret_sent = len(fitted.get("selected_evidence") or []), len(fitted.get("retrieved_evidence") or [])
    omitted_total = combined_stats["excluded_count"] + guard_info["evidence_omitted_count"]

    meta = {
        **combined_stats, "guard_info": guard_info, "selected_count": sel_sent, "retrieved_count": ret_sent,
        "total_evidence_sent": sel_sent + ret_sent, "groups_sent": len(fitted.get("event_groups") or []),
        "evidence_omitted_count": omitted_total,
        "compaction_reason": guard_info["omission_reason"] or combined_stats.get("exclusion_reason"),
        "sent_keys": sorted(sent_keys), "presented_keys": sorted(presented_keys | sent_keys),
    }
    logger.info(
        "Prepared agent input: agent=investigation retry=%d selected_supplied=%d retrieved_supplied=%d newly_retrieved=%d groups_supplied=%d budget=%d excluded=%d source_distribution=%s",
        state.get("retry_count", 0), sel_sent, ret_sent, len(new_keys), meta["groups_sent"], budget, omitted_total, combined_stats["source_distribution"],
    )
    return fitted, meta


def run_investigation(state: dict) -> dict:
    t0 = time.monotonic()
    retry = state.get("retry_count", 0)
    logger.info("Investigation Agent started retry=%d model=%s", retry, config.settings.llm_investigation_model, extra={"event": "agent_started", "stage": "investigation"})
    payload, meta = build_investigation_payload(state)
    result = invoke_structured(
        InvestigationOutput, SYSTEM_PROMPT, payload,
        model=config.settings.llm_investigation_model, agent_name="Investigation Agent", attempt=retry, payload_meta=meta,
    )
    state["presented_evidence_keys"] = meta["presented_keys"]
    out = result.model_dump()
    logger.info("Investigation Agent completed retry=%d sufficient=%s requests=%d duration_ms=%d", retry, out.get("evidence_sufficient"), len(out.get("evidence_requests", [])), int((time.monotonic() - t0) * 1000), extra={"event": "agent_completed", "stage": "investigation"})
    return out
