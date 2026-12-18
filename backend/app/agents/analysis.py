import logging
import time

from app.agents.llm import (
    compact_evidence_with_stats,
    compact_groups,
    compact_log_statistics,
    enforce_payload_budget,
    invoke_structured,
)
from app.core import config
from app.schemas.agents import AnalysisOutput

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "You are the Analysis Agent (Agent 1) for LogLens. "
    "Analyze the provided log statistics, event groups, and initial evidence. "
    "Classify incident_category, estimate severity, list affected_services, "
    "summarize initial_observations, and identify investigation_targets. "
    "Do NOT invent root causes or facts not present in the logs. "
    "Return a valid structured JSON response matching the AnalysisOutput schema: "
    "include all required fields (incident_category as a string; severity as one of CRITICAL, HIGH, MEDIUM, LOW) "
    "with their exact types, use only permitted enum values, use empty lists only where allowed, "
    "and output no Markdown fences or additional prose outside the structured response."
)


def build_analysis_payload(state: dict) -> tuple[dict, dict]:
    budget = config.settings.analysis_evidence_budget
    compacted_evidence, ev_stats = compact_evidence_with_stats(
        state["selected_evidence"], limit=budget
    )
    compacted_groups = compact_groups(state["event_groups"])
    payload = {
        "log_statistics": compact_log_statistics(state.get("log_statistics")),
        "event_groups": compacted_groups,
        "selected_evidence": compacted_evidence,
        "evidence_selection_metadata": ev_stats,
    }
    fitted_payload, guard_info = enforce_payload_budget(payload, SYSTEM_PROMPT, AnalysisOutput)
    ev_stats = {
        **ev_stats,
        "guard_info": guard_info,
        "selected_count": len(fitted_payload.get("selected_evidence") or []),
        "retrieved_count": 0,
        "total_evidence_sent": len(fitted_payload.get("selected_evidence") or []),
        "groups_sent": len(fitted_payload.get("event_groups") or []),
        "evidence_omitted_count": ev_stats["excluded_count"] + guard_info["evidence_omitted_count"],
        "compaction_reason": guard_info["omission_reason"] or ev_stats.get("exclusion_reason"),
    }
    logger.info(
        "Prepared agent input: agent=analysis evidence_supplied=%d groups_supplied=%d budget=%d excluded=%d source_distribution=%s",
        ev_stats["total_evidence_sent"],
        ev_stats["groups_sent"],
        ev_stats["budget"],
        ev_stats["evidence_omitted_count"],
        ev_stats["source_distribution"],
    )
    return fitted_payload, ev_stats


def run_analysis(state: dict) -> dict:
    t0 = time.monotonic()
    logger.info(
        "Analysis Agent started model=%s",
        config.settings.llm_analysis_model,
        extra={"event": "agent_started", "stage": "analysis"},
    )
    payload, ev_stats = build_analysis_payload(state)
    result = invoke_structured(
        AnalysisOutput,
        SYSTEM_PROMPT,
        payload,
        model=config.settings.llm_analysis_model,
        agent_name="Analysis Agent",
        attempt=1,
        payload_meta=ev_stats,
    )
    out = result.model_dump()
    logger.info(
        "Analysis Agent completed category=%s severity=%s duration_ms=%d",
        out.get("incident_category"),
        out.get("severity"),
        int((time.monotonic() - t0) * 1000),
        extra={"event": "agent_completed", "stage": "analysis"},
    )
    return out
