import json

from app.log_processing.parsers.common import EMPTY_ORIGIN, make_record


def parse_jsonl(raw: str, source_file: str, line_number: int) -> dict:
    s = raw.rstrip("\r\n")
    try:
        d = json.loads(s)
        if isinstance(d, dict):
            ts, sev = d.get("timestamp") or d.get("time"), d.get("severity") or d.get("level")
            svc, req = d.get("service") or d.get("logger"), d.get("request_id") or d.get("trace_id")
            origin = {
                "timestamp": "json" if ts else "none", "severity": "json" if sev else "none",
                "service": "json" if d.get("service") else ("json_logger" if d.get("logger") else "none"),
                "request_id": "json" if req else "none",
            }
            return make_record(
                ts=ts, sev=sev, svc=svc, msg=str(d.get("message") or d.get("msg") or s), req_id=req,
                source_file=source_file, line_number=line_number, raw=s, fmt="jsonl",
                status="parsed" if (ts or sev or svc) else "partial", origin=origin,
            )
    except json.JSONDecodeError:
        pass
    return make_record(
        ts=None, sev=None, svc=None, msg=s, req_id=None, source_file=source_file,
        line_number=line_number, raw=s, fmt="jsonl", status="unparsed", origin=dict(EMPTY_ORIGIN),
    )
