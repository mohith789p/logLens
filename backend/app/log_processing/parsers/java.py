import re

from app.log_processing.parsers.common import EMPTY_ORIGIN, SVC_KV_RE, extract_req_id, make_record

JAVA_SPRING_RE = re.compile(
    r"^(?P<ts>\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:[.,]\d{3,6})?(?:Z|[+-]\d{2}:?\d{2})?)\s+"
    r"(?P<sev>TRACE|DEBUG|INFO|WARN|WARNING|ERROR|FATAL)\s+(?:(?P<pid>\d+)\s+---\s+\[(?P<thread>[^\]]+)\]\s+)?"
    r"(?P<logger>[a-zA-Z0-9_$.]+)\s*[:\-]\s*(?P<msg>.*)$"
)
JAVA_CONT_RE = re.compile(r"^(?:\s*at\s+[a-zA-Z0-9_.$<>]+\([^\)]*\)|\s*Caused by:\s+.*|\s*Suppressed:\s+.*|\s*\.\.\.\s+\d+\s+more\s*)$")


def parse_java_log(raw: str, source_file: str, line_number: int) -> dict:
    s, origin = raw.rstrip("\r\n"), dict(EMPTY_ORIGIN)
    if m := JAVA_SPRING_RE.match(s):
        body = m.group("msg").strip()
        m_kv = SVC_KV_RE.search(body)
        svc = m_kv.group(1) if m_kv else m.group("logger").split(".")[-1]
        origin.update({"timestamp": "parsed", "severity": "parsed", "service": "explicit_kv" if m_kv else "spring_logger"})
        req_id, msg = extract_req_id(body)
        if req_id:
            origin["request_id"] = "parsed"
        return make_record(
            ts=m.group("ts").replace(",", "."), sev=m.group("sev"), svc=svc, msg=msg or body or s,
            req_id=req_id, source_file=source_file, line_number=line_number, raw=s, fmt="java_log", status="parsed", origin=origin,
        )
    return make_record(ts=None, sev=None, svc=None, msg=s, req_id=None, source_file=source_file, line_number=line_number, raw=s, fmt="java_log", status="unparsed", origin=origin)
