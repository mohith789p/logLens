import logging

logger = logging.getLogger(__name__)


def _matches_time(ts: str | None, start: str | None, end: str | None) -> bool:
    if not start and not end:
        return True
    if not ts:
        return False
    # Compare HH:MM:SS substring if short time given, else full ISO string
    cmp_ts = ts[11:19] if (start and len(start) <= 8 and len(ts) >= 19) else ts
    if start and cmp_ts < start:
        return False
    if end and cmp_ts > end:
        return False
    return True


def _matches_target(rec: dict, target: str) -> bool:
    if not target or target == "all":
        return True

    svc = (rec.get("service") or "").lower().strip()
    src = (rec.get("source_file") or "").lower().strip()

    if svc and svc != "unknown":
        if target in svc:
            return True
        # Only match filename against a record with a valid service if target explicitly names a file
        if ("." in target or target.endswith((".log", ".txt"))) and target in src:
            return True
        return False

    # When service metadata is missing/unknown, fall back to source_file matching
    return bool(src and target in src)


def retrieve_evidence(
    records: list[dict], request: dict, max_results: int = 25, context: int = 1
) -> list[dict]:
    target = (request.get("target") or "").lower().strip()
    source_file_filter = (request.get("source_file") or "").lower().strip()
    keywords = [str(k).lower() for k in (request.get("keywords") or []) if k]
    req_id = (request.get("request_id") or "").strip()
    time_range = request.get("time_range") or {}
    start = time_range.get("start")
    end = time_range.get("end")

    matched_indices: set[int] = set()
    direct_matches = 0
    for idx, rec in enumerate(records):
        if source_file_filter and source_file_filter not in (rec.get("source_file") or "").lower():
            continue
        if not _matches_target(rec, target):
            continue
        if req_id and (rec.get("request_id") or "").lower() != req_id.lower():
            continue
        if not _matches_time(rec.get("timestamp"), start, end):
            continue
        raw_lower = (rec.get("raw") or "").lower()
        if keywords and not any(kw in raw_lower for kw in keywords):
            continue

        direct_matches += 1
        rec_file = rec.get("source_file")
        lo = max(0, idx - context)
        hi = min(len(records), idx + context + 1)
        for nbr in range(lo, hi):
            if records[nbr].get("source_file") == rec_file:
                matched_indices.add(nbr)
        if len(matched_indices) >= max_results:
            break

    results = [records[i] for i in sorted(matched_indices)][:max_results]
    logger.info(
        "Evidence retrieval: target=%s source_file=%s request_id=%s time_range=%s-%s keywords=%s direct_matches=%d returned=%d",
        target or "all",
        source_file_filter or "*",
        req_id or "*",
        start or "*",
        end or "*",
        keywords,
        direct_matches,
        len(results),
    )
    return results
