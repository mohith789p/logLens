from collections import Counter, defaultdict
import logging

logger = logging.getLogger(__name__)

SUSPICIOUS_KEYWORDS = (
    "timeout", "timed out", "exception", "failed", "error", "refused",
    "exhausted", "unauthorized", "invalid token", "500", "502", "503", "504",
)
SEVERITY_TIER = {"CRITICAL": 0, "ERROR": 1, "WARNING": 2}


def is_suspicious(record: dict) -> bool:
    if record.get("severity") in ("ERROR", "CRITICAL", "WARNING"):
        return True
    msg_lower = (record.get("message") or "").lower()
    return any(kw in msg_lower for kw in SUSPICIOUS_KEYWORDS)


def _priority_tier(record: dict) -> int:
    sev = record.get("severity", "UNKNOWN")
    return SEVERITY_TIER[sev] if sev in SEVERITY_TIER else (3 if is_suspicious(record) else 4)


def _interleave_files(
    queues: dict[str, list[int]], files_order: list[str], selected: set[int], max_items: int
) -> None:
    progressed = True
    while progressed and len(selected) < max_items:
        progressed = False
        for sf in files_order:
            while queues[sf]:
                idx = queues[sf].pop(0)
                if idx not in selected:
                    selected.add(idx)
                    progressed = True
                    break
            if len(selected) >= max_items:
                break


def select_initial_evidence_with_stats(
    records: list[dict], max_items: int = 30, context_radius: int = 1
) -> tuple[list[dict], dict]:
    """Deterministically select initial evidence across all files and services."""
    if not records or max_items <= 0:
        return [], {
            "total_available": len(records), "selected_count": 0,
            "excluded_count": len(records), "budget": max_items,
            "by_service": {}, "by_severity": {},
        }

    files_order: list[str] = []
    by_file: dict[str, list[int]] = defaultdict(list)
    for idx, rec in enumerate(records):
        sf = rec.get("source_file", "unknown")
        if sf not in by_file:
            files_order.append(sf)
        by_file[sf].append(idx)

    selected_indices: set[int] = set()
    seen_file_svc: set[tuple[str, str]] = set()

    # Stage 1: Reserve top-priority representation per (source_file, service)
    for idx in sorted(range(len(records)), key=lambda i: (_priority_tier(records[i]), i)):
        if len(selected_indices) >= max_items:
            break
        key = (records[idx].get("source_file", "unknown"), records[idx].get("service", "unknown"))
        if key not in seen_file_svc:
            seen_file_svc.add(key)
            selected_indices.add(idx)

    # Stage 2: Interleave CRITICAL -> ERROR -> WARNING -> suspicious INFO across files
    for tier in (0, 1, 2, 3):
        if len(selected_indices) >= max_items:
            break
        queues = {
            sf: [i for i in by_file[sf] if _priority_tier(records[i]) == tier and i not in selected_indices]
            for sf in files_order
        }
        _interleave_files(queues, files_order, selected_indices, max_items)

    # Stage 3: Add same-file context around high-severity anchors, then remaining INFOs
    if context_radius > 0 and len(selected_indices) < max_items:
        for anchor in [i for i in sorted(selected_indices) if _priority_tier(records[i]) <= 2]:
            sf = records[anchor].get("source_file")
            for nbr in range(max(0, anchor - context_radius), min(len(records), anchor + context_radius + 1)):
                if len(selected_indices) >= max_items:
                    break
                if records[nbr].get("source_file") == sf:
                    selected_indices.add(nbr)

    if len(selected_indices) < max_items:
        rem_queues = {sf: [i for i in by_file[sf] if i not in selected_indices] for sf in files_order}
        _interleave_files(rem_queues, files_order, selected_indices, max_items)

    selected = [records[i] for i in sorted(selected_indices)][:max_items]
    stats = {
        "total_available": len(records),
        "selected_count": len(selected),
        "excluded_count": max(0, len(records) - len(selected)),
        "budget": max_items,
        "by_service": dict(Counter(r.get("service", "unknown") for r in selected)),
        "by_severity": dict(Counter(r.get("severity", "UNKNOWN") for r in selected)),
    }
    logger.info(
        "Initial evidence selected: available=%d selected=%d excluded=%d budget=%d by_service=%s by_severity=%s",
        stats["total_available"], stats["selected_count"], stats["excluded_count"],
        stats["budget"], stats["by_service"], stats["by_severity"],
    )
    return selected, stats


def select_initial_evidence(
    records: list[dict], max_items: int = 30, context_radius: int = 1
) -> list[dict]:
    selected, _ = select_initial_evidence_with_stats(records, max_items=max_items, context_radius=context_radius)
    return selected
