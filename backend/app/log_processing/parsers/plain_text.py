from app.log_processing.parsers.common import (
    EMPTY_ORIGIN,
    POS_SVC_RE,
    SEV_RE,
    SEV_START_RE,
    SVC_BRACKET_RE,
    SVC_KV_RE,
    TS_RE,
    extract_req_id,
    make_record,
)


def parse_plain_text(raw: str, source_file: str, line_number: int) -> dict:
    s, rest, origin = raw.rstrip("\r\n"), raw.rstrip("\r\n"), dict(EMPTY_ORIGIN)
    ts = sev = svc = None
    if m := TS_RE.match(rest):
        ts, origin["timestamp"], rest = m.group("ts"), "parsed", rest[m.end():]
    if m := SEV_START_RE.match(rest):
        sev, origin["severity"], rest = m.group(1), "parsed", rest[m.end():].strip()
    elif m := SEV_RE.search(rest):
        sev, origin["severity"] = m.group(1), "parsed"
    if m := SVC_KV_RE.search(rest):
        svc, origin["service"], rest = m.group(1), "explicit_kv", (rest[:m.start()] + rest[m.end():]).strip()
    elif m := (SVC_BRACKET_RE.match(rest) or SVC_BRACKET_RE.search(rest)):
        svc, origin["service"], rest = m.group(1), "bracket", (rest[:m.start()] + rest[m.end():]).strip()
    elif origin["severity"] == "parsed" and (m := POS_SVC_RE.match(rest)):
        svc, origin["service"], rest = m.group(1), "positional", rest[m.end():].strip()
    req_id, cleaned = extract_req_id(rest)
    if req_id:
        origin["request_id"] = "parsed"
    status = "parsed" if (ts and sev and svc) else ("partial" if (ts or sev or svc or req_id) else "unparsed")
    return make_record(
        ts=ts, sev=sev, svc=svc, msg=" ".join(cleaned.split()) or s, req_id=req_id,
        source_file=source_file, line_number=line_number, raw=s, fmt="plain_text", status=status, origin=origin,
    )
