import logging
import time

from app.agents.llm import invoke_structured
from app.agents.recommendation_dedup import deduplicate_recommendations
from app.core import config
from app.schemas.agents import ResolutionOutput

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "You are the Resolution Agent (Agent 3) for LogLens. "
    "Based on initial analysis, validated root-cause findings, and validation limitations, "
    "recommend prioritized short_term_actions (mitigation/troubleshooting) and "
    "long_term_actions (preventive). Distinguish confirmed fixes from conditional "
    "suggestions and state limitations honestly. "
    "Return a valid structured JSON response matching the ResolutionOutput schema: "
    "include all required fields (action and reason for each recommendation item) with their exact types, "
    "use only permitted enum values for priority (HIGH, MEDIUM, LOW), "
    "use empty lists only where allowed, and output no Markdown fences or additional prose outside the structured response."
)


def run_resolution(state: dict) -> dict:
    t0 = time.monotonic()
    logger.info(
        "Resolution Agent started model=%s",
        config.settings.llm_resolution_model,
        extra={"event": "agent_started", "stage": "resolution"},
    )
    payload = {
        "initial_analysis": state.get("initial_analysis"),
        "investigation_findings": state.get("investigation_findings"),
        "evidence_validation": state.get("evidence_validation"),
    }
    result = invoke_structured(
        ResolutionOutput,
        SYSTEM_PROMPT,
        payload,
        model=config.settings.llm_resolution_model,
        agent_name="Resolution Agent",
        attempt=1,
    )
    out = deduplicate_recommendations(result.model_dump())
    logger.info(
        "Resolution Agent completed short_term=%d long_term=%d duration_ms=%d",
        len(out["short_term_actions"]),
        len(out["long_term_actions"]),
        int((time.monotonic() - t0) * 1000),
        extra={"event": "agent_completed", "stage": "resolution"},
    )
    return out
