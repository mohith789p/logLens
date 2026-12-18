import json
import logging
import re
import time
from typing import TypeVar
from urllib.parse import urlparse
from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel

from app.agents.compaction import (
    compact_evidence,
    compact_evidence_with_stats,
    compact_groups,
    compact_log_statistics,
)
from app.agents.payload_guard import PayloadTooLargeError, enforce_payload_budget
from app.core import config
from app.integrations.groq.client import get_llm

logger = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)
RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}
STRUCTURED_OUTPUT_METHOD = "json_schema"
_SECRET_RE = re.compile(r"\b(?:sk|gsk|Bearer\s+)[A-Za-z0-9_\-]{8,}\b")

__all__ = [
    "PayloadTooLargeError",
    "compact_evidence",
    "compact_evidence_with_stats",
    "compact_groups",
    "compact_log_statistics",
    "enforce_payload_budget",
    "invoke_structured",
]


def _get_status_code(exc: Exception) -> int | None:
    code = getattr(exc, "status_code", None)
    if isinstance(code, int):
        return code
    resp_code = getattr(getattr(exc, "response", None), "status_code", None)
    return resp_code if isinstance(resp_code, int) else None


def _get_provider_name() -> str:
    base_url = config.settings.llm_base_url
    if not base_url:
        return "openai"
    host = (urlparse(base_url).hostname or "").lower()
    return "groq" if "groq" in host else (host or "custom")


def _get_provider_error_code(exc: Exception) -> str | None:
    body = getattr(exc, "body", None)
    if isinstance(body, dict):
        if isinstance(body.get("code"), str):
            return body["code"]
        err = body.get("error")
        if isinstance(err, dict) and isinstance(err.get("code"), str):
            return err["code"]
    return None


def _sanitize_error_detail(exc: Exception) -> str:
    body = getattr(exc, "body", None)
    if isinstance(body, dict):
        err = body.get("error")
        raw = body.get("message") or (err.get("message") if isinstance(err, dict) else None)
        detail = str(raw or exc)
    else:
        detail = str(exc)
    return _SECRET_RE.sub("[REDACTED]", detail)[:240]


def invoke_structured(
    schema: type[T],
    system_prompt: str,
    payload: dict,
    model: str | None = None,
    max_retries: int = 3,
    agent_name: str = "unknown",
    attempt: int = 0,
    payload_meta: dict | None = None,
) -> T:
    resolved_model = model or config.settings.llm_model
    human_json = json.dumps(payload, default=str)
    human_chars = len(human_json)
    system_chars = len(system_prompt)
    schema_chars = len(json.dumps(schema.model_json_schema()))
    max_chars = config.settings.max_llm_payload_chars

    meta = payload_meta or {}
    sel_count = meta.get("selected_count", len(payload.get("selected_evidence") or []))
    ret_count = meta.get("retrieved_count", len(payload.get("retrieved_evidence") or []))
    total_ev = meta.get("total_evidence_sent", sel_count + ret_count)
    groups_sent = meta.get("groups_sent", len(payload.get("event_groups") or []))
    omitted_count = meta.get("evidence_omitted_count", 0)
    guard_status = "passed" if human_chars <= max_chars else "failed"

    logger.info(
        "LLM payload prepared agent=%s model=%s attempt=%d human_payload_chars=%d system_prompt_chars=%d schema_chars=%d selected_evidence_count=%d retrieved_evidence_count=%d total_evidence_sent=%d event_groups_sent=%d evidence_omitted_count=%d compaction_reason=%s payload_guard=%s",
        agent_name, resolved_model, attempt, human_chars, system_chars, schema_chars,
        sel_count, ret_count, total_ev, groups_sent, omitted_count, meta.get("compaction_reason"), guard_status,
    )
    if guard_status == "failed":
        raise PayloadTooLargeError(
            f"{agent_name} payload ({human_chars} chars) exceeds MAX_LLM_PAYLOAD_CHARS ({max_chars}) after compaction."
        )

    llm = get_llm(resolved_model).with_structured_output(schema, strict=True)
    messages = [SystemMessage(content=system_prompt), HumanMessage(content=human_json)]
    for retry_idx in range(max_retries + 1):
        try:
            return llm.invoke(messages)  # type: ignore[return-value]
        except Exception as exc:
            status_code = _get_status_code(exc)
            if status_code not in RETRYABLE_STATUS_CODES or retry_idx == max_retries:
                logger.error(
                    "Structured output failed agent=%s model=%s attempt=%d provider=%s method=%s status_code=%s error_code=%s detail=%s",
                    agent_name, resolved_model, attempt, _get_provider_name(),
                    STRUCTURED_OUTPUT_METHOD, status_code, _get_provider_error_code(exc), _sanitize_error_detail(exc),
                )
                raise
            time.sleep(16 * (2**retry_idx))
    raise RuntimeError("Unreachable retry loop exit")
