from collections import Counter

from app.core import config
from app.log_processing.detection import SEVERITY_TIER, select_initial_evidence_with_stats

SEVERITY_RANK = SEVERITY_TIER
_TRUNC_SUFFIX = "...[truncated]"


def record_key(rec: dict) -> tuple[str, int]:
    return (rec.get("source_file", ""), int(rec.get("line_number") or 0))


def compact_log_statistics(stats: dict | None) -> dict:
    """Return model-facing log statistics without bulky file_metadata or duplicate selection stats."""
    if not stats:
        return {}
    slim = {
        k: v for k, v in stats.items() if k not in ("file_metadata", "evidence_selection")
    }
    file_meta = stats.get("file_metadata")
    if isinstance(file_meta, dict) and file_meta:
        parser_quality: dict[str, dict] = {}
        for fname, meta in file_meta.items():
            entry: dict = {
                "format": meta.get("detected_format"),
                "parsed": meta.get("parsed_records", 0),
                "partial": meta.get("partial_records", 0),
                "unparsed": meta.get("unparsed_records", 0),
            }
            if meta.get("confidence") is not None:
                entry["confidence"] = meta["confidence"]
            if meta.get("ambiguous") is not None:
                entry["ambiguous"] = meta["ambiguous"]
            parser_quality[fname] = entry
        slim["parser_quality"] = parser_quality
    return slim


def truncate_raw(raw: str, limit: int) -> str:
    if limit <= 0:
        return ""
    if len(raw) <= limit:
        return raw
    if limit <= len(_TRUNC_SUFFIX):
        return raw[:limit]
    return raw[: limit - len(_TRUNC_SUFFIX)] + _TRUNC_SUFFIX


def format_record(r: dict, raw_limit: int | None = None) -> dict:
    limit = raw_limit if raw_limit is not None else config.settings.max_record_raw_chars
    return {
        "source_file": r.get("source_file"),
        "line_number": r.get("line_number"),
        "timestamp": r.get("timestamp"),
        "severity": r.get("severity"),
        "service": r.get("service"),
        "request_id": r.get("request_id"),
        "raw": truncate_raw(r.get("raw") or "", limit),
    }


def compact_evidence_with_stats(
    items: list[dict],
    limit: int | None = None,
    prioritize_keys: set[tuple[str, int]] | None = None,
    raw_limit: int | None = None,
) -> tuple[list[dict], dict]:
    """Select and compact evidence within budget while preserving severity & source diversity."""
    budget = limit if limit is not None else config.settings.analysis_evidence_budget
    total_available = len(items)

    if total_available <= budget:
        selected, exclusion_reason = items, None
    else:
        chosen: set[int] = set()
        if prioritize_keys:
            prio = sorted(
                (i for i, r in enumerate(items) if record_key(r) in prioritize_keys),
                key=lambda i: (SEVERITY_RANK.get(items[i].get("severity", ""), 3), i),
            )
            chosen.update(prio[: max(1, min(len(prio), budget // 2 + (budget % 2)))])

        if len(chosen) < budget:
            rem = [r for i, r in enumerate(items) if i not in chosen]
            div, _ = select_initial_evidence_with_stats(rem, max_items=budget - len(chosen), context_radius=0)
            div_keys = {(r.get("source_file"), r.get("line_number")) for r in div}
            for i, r in enumerate(items):
                if len(chosen) >= budget:
                    break
                if i not in chosen and (r.get("source_file"), r.get("line_number")) in div_keys:
                    chosen.add(i)

        selected = [items[i] for i in sorted(chosen)][:budget]
        exclusion_reason = f"Context budget ({budget}) exceeded ({total_available} available); retained prioritized, high-severity, and cross-file diverse records."

    compacted = [format_record(r, raw_limit=raw_limit) for r in selected]
    stats = {
        "total_available": total_available,
        "total_selected": len(selected),
        "total_passed": len(compacted),
        "excluded_count": max(0, total_available - len(compacted)),
        "budget": budget,
        "exclusion_reason": exclusion_reason,
        "source_distribution": dict(Counter(r.get("source_file", "unknown") for r in selected)),
    }
    return compacted, stats


def compact_evidence(
    items: list[dict], limit: int | None = None, prioritize_keys: set[tuple[str, int]] | None = None
) -> list[dict]:
    compacted, _ = compact_evidence_with_stats(items, limit=limit, prioritize_keys=prioritize_keys)
    return compacted


def format_sample_ref(ref: object) -> str:
    if isinstance(ref, dict):
        return f"{ref.get('source_file', 'unknown')}:{ref.get('line_number', 0)}"
    return str(ref)


def compact_groups(
    groups: list[dict],
    limit: int | None = None,
    sample_ref_limit: int = 2,
    pattern_limit: int = 160,
) -> list[dict]:
    selected = groups[:limit] if limit is not None else groups
    return [
        {
            "service": g.get("service"),
            "severity": g.get("severity"),
            "pattern": (g.get("pattern") or "")[:pattern_limit],
            "occurrences": g.get("occurrences"),
            "first_seen": g.get("first_seen"),
            "last_seen": g.get("last_seen"),
            "sample_refs": [format_sample_ref(r) for r in g.get("references", [])[:sample_ref_limit]],
        }
        for g in selected
    ]
