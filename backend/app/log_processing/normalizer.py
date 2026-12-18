import re
from datetime import datetime

SEVERITY_MAP = {
    "CRITICAL": "CRITICAL",
    "FATAL": "CRITICAL",
    "ERROR": "ERROR",
    "ERR": "ERROR",
    "WARN": "WARNING",
    "WARNING": "WARNING",
    "INFO": "INFO",
    "DEBUG": "DEBUG",
    "TRACE": "DEBUG",
}

UUID_RE = re.compile(
    r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I
)
NUM_RE = re.compile(r"\b\d+\b")


def normalize_timestamp(ts: str | None) -> str | None:
    if not ts:
        return None
    cleaned = ts.strip().replace(" ", "T")
    if cleaned.endswith("Z"):
        cleaned = cleaned[:-1] + "+00:00"
    try:
        return datetime.fromisoformat(cleaned).isoformat()
    except ValueError:
        return ts.strip()


def normalize_severity(sev: str | None) -> str:
    if not sev:
        return "UNKNOWN"
    return SEVERITY_MAP.get(sev.strip().upper(), "UNKNOWN")


def normalize_pattern(message: str) -> str:
    pattern = UUID_RE.sub("<UUID>", message)
    pattern = NUM_RE.sub("<NUM>", pattern)
    return " ".join(pattern.split())


def normalize_record(record: dict) -> dict:
    return {
        "timestamp": normalize_timestamp(record.get("timestamp")),
        "severity": normalize_severity(record.get("severity")),
        "service": record.get("service") or "unknown",
        "message": record.get("message") or "",
        "pattern": normalize_pattern(record.get("message") or ""),
        "request_id": record.get("request_id"),
        "source_file": record["source_file"],
        "line_number": record["line_number"],
        "end_line_number": record.get("end_line_number", record["line_number"]),
        "raw": record["raw"],
        "log_format": record.get("log_format", "unknown"),
        "parse_status": record.get("parse_status", "parsed"),
        "metadata_origin": dict(record.get("metadata_origin") or {}),
    }


def normalize_records(records: list[dict]) -> list[dict]:
    return [normalize_record(r) for r in records]
