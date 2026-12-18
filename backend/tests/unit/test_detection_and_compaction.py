from app.agents.llm import compact_evidence_with_stats, compact_groups, compact_log_statistics
from app.log_processing.detection import select_initial_evidence_with_stats


def _rec(sf: str, ln: int, sev: str, svc: str, msg: str = "msg") -> dict:
    return {
        "source_file": sf,
        "line_number": ln,
        "timestamp": f"2026-12-16T10:07:{ln:02d}",
        "severity": sev,
        "service": svc,
        "message": msg,
        "request_id": None,
        "raw": f"2026-12-16 10:07:{ln:02d} {sev} {svc} {msg}",
    }


def test_cross_file_and_severity_aware_selection():
    records = (
        [_rec("auth-service.log", i, "INFO", "auth-service") for i in range(1, 5)]
        + [_rec("database-service.log", i, "ERROR", "database-service", "pool exhausted") for i in range(1, 6)]
        + [_rec("payment-service.log", i, "ERROR", "payment-service", "payment failed") for i in range(1, 6)]
    )
    selected, stats = select_initial_evidence_with_stats(records, max_items=10)
    assert {r["source_file"] for r in selected} == {"auth-service.log", "database-service.log", "payment-service.log"}
    assert sum(1 for r in selected if r["service"] == "payment-service" and r["severity"] == "ERROR") >= 4
    assert stats["total_available"] == 14 and stats["selected_count"] == 10 and stats["excluded_count"] == 4


def test_compaction_budget_preserves_errors_and_stats():
    items = (
        [_rec("database-service.log", i, "INFO", "database-service") for i in range(1, 16)]
        + [_rec("payment-service.log", i, "ERROR", "payment-service", "acquisition failed") for i in range(1, 6)]
    )
    compacted, stats = compact_evidence_with_stats(items, limit=10)
    assert stats["total_available"] == 20
    assert stats["total_passed"] == 10
    assert stats["excluded_count"] == 10
    assert stats["exclusion_reason"] is not None
    assert sum(1 for r in compacted if r["service"] == "payment-service" and r["severity"] == "ERROR") == 5
    assert all({"source_file", "line_number", "timestamp", "service", "severity", "raw"} <= set(r) for r in compacted)


def test_compact_groups_preserves_first_and_last_seen():
    groups = [
        {
            "service": "payment-service",
            "severity": "ERROR",
            "pattern": "X" * 200,
            "occurrences": 5,
            "first_seen": "2026-12-16T10:07:05",
            "last_seen": "2026-12-16T10:09:18",
            "references": [{"source_file": "payment-service.log", "line_number": i} for i in range(1, 6)],
        }
    ]
    compacted = compact_groups(groups)
    assert compacted[0]["occurrences"] == 5
    assert compacted[0]["first_seen"] == "2026-12-16T10:07:05"
    assert compacted[0]["last_seen"] == "2026-12-16T10:09:18"
    assert compacted[0]["sample_refs"] == ["payment-service.log:1", "payment-service.log:2"]
    assert len(compacted[0]["pattern"]) == 160


def test_compact_log_statistics_preserves_parser_quality_and_drops_redundancy():
    stats = {
        "total_entries": 10,
        "error_count": 2,
        "file_metadata": {
            "app.log": {
                "detected_format": "plain_text",
                "confidence": 0.9,
                "ambiguous": False,
                "reason": "verbose reason string",
                "total_lines": 12,
                "parsed_records": 10,
                "partial_records": 0,
                "unparsed_records": 0,
            }
        },
        "evidence_selection": {"total_available": 10, "selected_count": 10},
    }
    slim = compact_log_statistics(stats)
    assert "file_metadata" not in slim
    assert "evidence_selection" not in slim
    assert slim["total_entries"] == 10
    assert slim["parser_quality"]["app.log"] == {
        "format": "plain_text",
        "parsed": 10,
        "partial": 0,
        "unparsed": 0,
        "confidence": 0.9,
        "ambiguous": False,
    }


def test_raw_truncation_is_explicit_and_respects_limit():
    long_rec = _rec("app.log", 1, "ERROR", "svc", "A" * 300)
    compacted, _ = compact_evidence_with_stats([long_rec], limit=5, raw_limit=100)
    assert len(compacted[0]["raw"]) == 100
    assert compacted[0]["raw"].endswith("...[truncated]")
    assert compacted[0]["source_file"] == "app.log"
    assert compacted[0]["timestamp"] == "2026-12-16T10:07:01"
