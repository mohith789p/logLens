from collections import Counter


def aggregate_statistics(records: list[dict], groups: list[dict]) -> dict:
    sev_counts = Counter(r["severity"] for r in records)
    svc_errors = Counter(
        r["service"] for r in records if r["severity"] in ("ERROR", "CRITICAL")
    )
    minute_errors = Counter(
        r["timestamp"][:16]
        for r in records
        if r["timestamp"] and r["severity"] in ("ERROR", "CRITICAL")
    )
    timestamps = [r["timestamp"] for r in records if r["timestamp"]]

    return {
        "total_entries": len(records),
        "error_count": sev_counts.get("ERROR", 0) + sev_counts.get("CRITICAL", 0),
        "warning_count": sev_counts.get("WARNING", 0),
        "info_count": sev_counts.get("INFO", 0),
        "severity_distribution": dict(sev_counts),
        "service_error_distribution": dict(svc_errors),
        "time_error_frequency": dict(sorted(minute_errors.items())),
        "first_occurrence": min(timestamps) if timestamps else None,
        "last_occurrence": max(timestamps) if timestamps else None,
        "unique_event_groups": len(groups),
    }
