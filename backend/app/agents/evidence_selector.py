from collections import Counter

from app.agents.compaction import SEVERITY_RANK, compact_evidence_with_stats, record_key


def _analysis_priority_keys(items: list[dict], initial_analysis: dict | None) -> set[tuple[str, int]]:
    if not initial_analysis:
        return set()
    terms = [
        str(x).lower()
        for x in (initial_analysis.get("affected_services") or []) + (initial_analysis.get("investigation_targets") or [])
        if x
    ]
    keys: set[tuple[str, int]] = set()
    for r in items:
        if r.get("severity") in ("CRITICAL", "ERROR"):
            keys.add(record_key(r))
        elif terms and any(t in " ".join(str(r.get(f) or "").lower() for f in ("service", "source_file", "raw")) for t in terms):
            keys.add(record_key(r))
    return keys


def _dedupe_pools(
    selected_items: list[dict], retrieved_items: list[dict]
) -> tuple[list[dict], set[tuple[str, int]], list[dict], set[tuple[str, int]]]:
    ret_keys: set[tuple[str, int]] = set()
    ret_deduped: list[dict] = []
    for r in retrieved_items:
        k = record_key(r)
        if k not in ret_keys:
            ret_keys.add(k)
            ret_deduped.append(r)

    sel_keys: set[tuple[str, int]] = set()
    sel_deduped: list[dict] = []
    for r in selected_items:
        k = record_key(r)
        if k not in ret_keys and k not in sel_keys:
            sel_keys.add(k)
            sel_deduped.append(r)
    return sel_deduped, sel_keys, ret_deduped, ret_keys


def _build_presented_refs(items: list[dict], presented_keys: set[tuple[str, int]], limit: int = 10) -> list[str]:
    if not presented_keys:
        return []
    seen_items = [r for r in items if record_key(r) in presented_keys]
    seen_items.sort(key=lambda r: (SEVERITY_RANK.get(r.get("severity", ""), 3), record_key(r)))
    return [
        f"{r.get('source_file', 'unknown')}:{r.get('line_number', 0)} ({r.get('severity', 'INFO')}, {r.get('service', 'unknown')})"
        for r in seen_items[:limit]
    ]


def select_investigation_evidence(
    selected_items: list[dict],
    retrieved_items: list[dict],
    new_items: list[dict],
    initial_analysis: dict | None,
    presented_keys: set[tuple[str, int]],
    budget: int,
) -> tuple[list[dict], list[dict], list[str], dict]:
    """Select up to `budget` combined records, avoiding resending already-presented raw records."""
    sel_deduped, sel_keys, ret_deduped, ret_keys = _dedupe_pools(selected_items, retrieved_items)
    all_pool = sel_deduped + ret_deduped
    total_available = len(all_pool)
    if budget <= 0 or total_available == 0:
        return [], [], [], {
            "total_available": total_available, "total_selected": 0, "total_passed": 0,
            "excluded_count": total_available, "budget": budget,
            "exclusion_reason": None if total_available == 0 else f"Budget ({budget}) exhausted.",
            "source_distribution": {},
        }

    unseen_pool = [r for r in all_pool if record_key(r) not in presented_keys]
    new_keys = {record_key(r) for r in new_items if record_key(r) not in presented_keys}
    prio_keys = _analysis_priority_keys(unseen_pool, initial_analysis)

    if new_keys and len(unseen_pool) > budget:
        new_pool = [r for r in ret_deduped if record_key(r) in new_keys]
        kept_new, _ = compact_evidence_with_stats(new_pool, limit=budget)
        kept_new_keys = {record_key(r) for r in kept_new}
        rem_budget = max(0, budget - len(kept_new))
        rem_pool = [r for r in unseen_pool if record_key(r) not in kept_new_keys]
        kept_rem, _ = (
            compact_evidence_with_stats(rem_pool, limit=rem_budget, prioritize_keys=prio_keys or None)
            if rem_budget > 0 and rem_pool
            else ([], {})
        )
        chosen = kept_new + kept_rem
        reason = f"Combined budget ({budget}) applied across {len(unseen_pool)} unpresented records; prioritized {len(kept_new)} newly retrieved records."
    else:
        chosen, stats = compact_evidence_with_stats(
            unseen_pool, limit=budget, prioritize_keys=(new_keys | prio_keys) or None
        )
        reason = stats.get("exclusion_reason")

    out_selected = [r for r in chosen if record_key(r) in sel_keys]
    out_retrieved = [r for r in chosen if record_key(r) in ret_keys]
    presented_refs = _build_presented_refs(all_pool, presented_keys)
    combined_stats = {
        "total_available": total_available,
        "total_selected": len(chosen),
        "total_passed": len(chosen),
        "excluded_count": max(0, total_available - len(chosen)),
        "budget": budget,
        "exclusion_reason": reason,
        "source_distribution": dict(Counter(r.get("source_file", "unknown") for r in chosen)),
    }
    return out_selected, out_retrieved, presented_refs, combined_stats
