import re

TS_RE = re.compile(r"^(?P<ts>\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:[.,]\d+)?(?:Z|[+-]\d{2}:?\d{2})?)\s+")
SEV_RE = re.compile(r"\b(CRITICAL|FATAL|ERROR|ERR|WARN|WARNING|INFO|DEBUG|TRACE)\b", re.I)
SEV_START_RE = re.compile(r"^(CRITICAL|FATAL|ERROR|ERR|WARN|WARNING|INFO|DEBUG|TRACE)\b[:\s-]*", re.I)
REQ_RE = re.compile(r"\b(?:request_id|req_id|trace_id)[=:\s]+([A-Za-z0-9_-]+)\b", re.I)
REQ_TOKEN_RE = re.compile(r"\b(REQ-\d+|PAY-\d+)\b")
SVC_BRACKET_RE = re.compile(r"\[([a-zA-Z0-9._-]+)\]")
SVC_KV_RE = re.compile(r"(?:^|\s)service[=:]([a-zA-Z0-9._-]+)\b", re.I)
POS_SVC_RE = re.compile(r"^([a-z][a-z0-9._-]*(?:[-_.][a-z0-9._-]+)+)\b(?:\s+|$)")
EMPTY_ORIGIN = {"timestamp": "none", "severity": "none", "service": "none", "request_id": "none"}


def make_record(
    *, ts: str | None, sev: str | None, svc: str | None, msg: str, req_id: str | None,
    source_file: str, line_number: int, raw: str, fmt: str, status: str, origin: dict[str, str],
) -> dict:
    return {
        "timestamp": ts, "severity": sev, "service": svc, "message": msg, "request_id": req_id,
        "source_file": source_file, "line_number": line_number, "end_line_number": line_number,
        "raw": raw, "log_format": fmt, "parse_status": status, "metadata_origin": origin,
    }


def extract_req_id(text: str) -> tuple[str | None, str]:
    if m := REQ_RE.search(text):
        return m.group(1), " ".join((text[:m.start()] + text[m.end():]).split())
    if m := REQ_TOKEN_RE.search(text):
        return m.group(1), text
    return None, text
