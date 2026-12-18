from copy import deepcopy
import json
from pydantic import BaseModel

from app.agents.compaction import SEVERITY_RANK, record_key, truncate_raw
from app.core import config


class PayloadTooLargeError(ValueError):
    """Raised when a model-facing payload exceeds MAX_LLM_PAYLOAD_CHARS after compaction."""


def _measure(payload: dict) -> int:
    return len(json.dumps(payload, default=str))


def _sync_notice(fitted: dict, reasons: list[str]) -> None:
    if reasons:
        fitted["payload_compaction_notice"] = "; ".join(reasons)


def _drop_lowest_priority_evidence(
    items: list[dict], protect_keys: set[tuple[str, int]]
) -> tuple[list[dict], int]:
    """Drop one lowest-priority, non-protected evidence record."""
    if not items:
        return items, 0
    non_protected = [
        (SEVERITY_RANK.get(r.get("severity", ""), 3), idx)
        for idx, r in enumerate(items)
        if record_key(r) not in protect_keys and SEVERITY_RANK.get(r.get("severity", ""), 3) >= 2
    ]
    if not non_protected:
        return items, 0
    drop_idx = max(non_protected)[1]
    return [r for i, r in enumerate(items) if i != drop_idx], 1


def _strip_metadata_and_stats(fitted: dict, limit: int, reasons: list[str]) -> None:
    if "evidence_selection_metadata" in fitted:
        fitted.pop("evidence_selection_metadata", None)
        reasons.append("removed evidence_selection_metadata")
    stats = fitted.get("log_statistics")
    if isinstance(stats, dict):
        if "parser_quality" in stats:
            stats.pop("parser_quality", None)
            reasons.append("removed log_statistics.parser_quality")
        if _measure(fitted) > limit and "time_error_frequency" in stats:
            stats.pop("time_error_frequency", None)
            reasons.append("removed log_statistics.time_error_frequency")
    _sync_notice(fitted, reasons)


def _compact_event_groups(fitted: dict, limit: int, reasons: list[str]) -> int:
    groups = fitted.get("event_groups")
    if _measure(fitted) <= limit or not isinstance(groups, list) or not groups:
        return 0
    for g in groups:
        g["pattern"] = (g.get("pattern") or "")[:100]
        g["sample_refs"] = (g.get("sample_refs") or [])[:1]
    reasons.append("compacted event_groups pattern/sample_refs")
    _sync_notice(fitted, reasons)

    groups_omitted = 0
    while _measure(fitted) > limit and len(groups) > 2:
        drop_i = max(
            range(len(groups)),
            key=lambda i: (SEVERITY_RANK.get(groups[i].get("severity", ""), 3), -(groups[i].get("occurrences") or 0), i),
        )
        groups.pop(drop_i)
        groups_omitted += 1
    if groups_omitted:
        reasons.append(f"dropped {groups_omitted} lower-priority event_groups")
        _sync_notice(fitted, reasons)
    return groups_omitted


def _trim_evidence_lists(
    fitted: dict, limit: int, protected: set[tuple[str, int]], reasons: list[str]
) -> int:
    evidence_omitted = 0
    for ev_key in ("selected_evidence", "retrieved_evidence"):
        ev_list = fitted.get(ev_key)
        if not isinstance(ev_list, list):
            continue
        while _measure(fitted) > limit and len(ev_list) > 1:
            new_list, dropped = _drop_lowest_priority_evidence(ev_list, protected)
            if not dropped:
                break
            ev_list[:] = new_list
            evidence_omitted += dropped
    if evidence_omitted:
        reasons.append(f"dropped {evidence_omitted} lower-severity evidence records")
        _sync_notice(fitted, reasons)
    return evidence_omitted


def _truncate_evidence_raw(fitted: dict, limit: int, reasons: list[str]) -> None:
    for raw_cap in (150, 100):
        if _measure(fitted) <= limit:
            break
        changed = False
        for ev_key in ("selected_evidence", "retrieved_evidence"):
            for rec in fitted.get(ev_key) or []:
                raw_val = rec.get("raw") or ""
                if len(raw_val) > raw_cap:
                    rec["raw"] = truncate_raw(raw_val, raw_cap)
                    changed = True
        if changed:
            reasons.append(f"truncated evidence raw text to {raw_cap} chars")
            _sync_notice(fitted, reasons)


def enforce_payload_budget(
    payload: dict,
    system_prompt: str,
    schema: type[BaseModel],
    max_payload_chars: int | None = None,
    protect_keys: set[tuple[str, int]] | None = None,
) -> tuple[dict, dict]:
    """Ensure serialized human payload fits within max_payload_chars via controlled compaction."""
    limit = max_payload_chars if max_payload_chars is not None else config.settings.max_llm_payload_chars
    fitted = deepcopy(payload)
    reasons: list[str] = []
    evidence_omitted = 0
    groups_omitted = 0

    if _measure(fitted) > limit:
        _strip_metadata_and_stats(fitted, limit, reasons)
        groups_omitted = _compact_event_groups(fitted, limit, reasons)
        evidence_omitted = _trim_evidence_lists(fitted, limit, protect_keys or set(), reasons)
        _truncate_evidence_raw(fitted, limit, reasons)

    final_chars = _measure(fitted)
    guard_info = {
        "passed": final_chars <= limit,
        "compacted": bool(reasons),
        "human_chars": final_chars,
        "system_chars": len(system_prompt),
        "schema_chars": len(json.dumps(schema.model_json_schema())),
        "max_payload_chars": limit,
        "evidence_omitted_count": evidence_omitted,
        "groups_omitted_count": groups_omitted,
        "omission_reason": "; ".join(reasons) if reasons else None,
    }
    return fitted, guard_info
