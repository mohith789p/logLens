import re

from app.log_processing.parsers.common import EMPTY_ORIGIN, extract_req_id, make_record

PY_LOG_RE = re.compile(
    r"^(?P<ts>\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:,\d{3}|\.\d+)?)\s+"
    r"(?:-\s*(?P<l1>[a-zA-Z0-9_.-]+)\s*-\s*(?P<s1>CRITICAL|FATAL|ERROR|WARNING|WARN|INFO|DEBUG)\s*-\s*"
    r"|(?P<s2>CRITICAL|FATAL|ERROR|WARNING|WARN|INFO|DEBUG)\s+(?:\[(?P<l2>[a-zA-Z0-9_.-]+)\]|(?P<l3>[a-zA-Z0-9_.]+):)\s*)(?P<msg>.*)$"
)
PY_COLON_RE = re.compile(r"^(?P<sev>CRITICAL|FATAL|ERROR|WARNING|WARN|INFO|DEBUG):(?P<logger>[a-zA-Z0-9_.-]+):(?P<msg>.*)$")
PY_TB_CONT_RE = re.compile(r"^(?:Traceback \(most recent call last\):\s*$|\s+File \".*\", line \d+.*|\s{2,}\S.*|[A-Za-z_][A-Za-z0-9_.]*(?:Error|Exception|Warning):\s*.*)$")


def parse_python_log(raw: str, source_file: str, line_number: int) -> dict:
    s, origin = raw.rstrip("\r\n"), dict(EMPTY_ORIGIN)
    if m := PY_LOG_RE.match(s):
        logger_name = m.group("l1") or m.group("l2") or m.group("l3")
        svc = logger_name.split(".")[0] if logger_name else None
        req_id, msg = extract_req_id(m.group("msg").strip())
        origin.update({"timestamp": "parsed", "severity": "parsed", "service": "python_logger" if svc else "none", "request_id": "parsed" if req_id else "none"})
        return make_record(
            ts=m.group("ts").replace(",", "."), sev=m.group("s1") or m.group("s2"), svc=svc, msg=msg or s,
            req_id=req_id, source_file=source_file, line_number=line_number, raw=s, fmt="python_log", status="parsed", origin=origin,
        )
    if m := PY_COLON_RE.match(s):
        svc = m.group("logger").split(".")[0]
        req_id, msg = extract_req_id(m.group("msg").strip())
        origin.update({"severity": "parsed", "service": "python_logger", "request_id": "parsed" if req_id else "none"})
        return make_record(
            ts=None, sev=m.group("sev"), svc=svc, msg=msg or s, req_id=req_id,
            source_file=source_file, line_number=line_number, raw=s, fmt="python_log", status="partial", origin=origin,
        )
    return make_record(ts=None, sev=None, svc=None, msg=s, req_id=None, source_file=source_file, line_number=line_number, raw=s, fmt="python_log", status="unparsed", origin=origin)
