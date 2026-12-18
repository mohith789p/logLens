from collections import defaultdict


def group_events(records: list[dict]) -> list[dict]:
    buckets: dict[tuple[str, str, str], list[dict]] = defaultdict(list)
    for rec in records:
        key = (rec["service"], rec["severity"], rec["pattern"])
        buckets[key].append(rec)

    groups: list[dict] = []
    for (service, severity, pattern), items in buckets.items():
        timestamps = [i["timestamp"] for i in items if i["timestamp"]]
        groups.append(
            {
                "service": service,
                "severity": severity,
                "pattern": pattern,
                "occurrences": len(items),
                "first_seen": min(timestamps) if timestamps else None,
                "last_seen": max(timestamps) if timestamps else None,
                "references": [
                    {
                        "source_file": i["source_file"],
                        "line_number": i["line_number"],
                    }
                    for i in items
                ],
            }
        )

    groups.sort(key=lambda g: g["occurrences"], reverse=True)
    return groups
