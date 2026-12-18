from dataclasses import dataclass, field
import json
import logging
from pathlib import Path
from typing import Callable

from app.log_processing.parsers.common import POS_SVC_RE, SEV_RE, SEV_START_RE, SVC_BRACKET_RE, SVC_KV_RE, TS_RE
from app.log_processing.parsers.java import JAVA_CONT_RE, JAVA_SPRING_RE, parse_java_log
from app.log_processing.parsers.jsonl import parse_jsonl
from app.log_processing.parsers.plain_text import parse_plain_text
from app.log_processing.parsers.python import PY_COLON_RE, PY_LOG_RE, PY_TB_CONT_RE, parse_python_log

logger = logging.getLogger(__name__)

PARSER_REGISTRY: dict[str, Callable[[str, str, int], dict]] = {
    "jsonl": parse_jsonl,
    "plain_text": parse_plain_text,
    "python_log": parse_python_log,
    "java_log": parse_java_log,
}


@dataclass
class FormatDetectionResult:
    format_name: str
    confidence: float
    ambiguous: bool
    scores: dict[str, float] = field(default_factory=dict)
    reason: str = ""


def _score_line(fmt: str, line: str) -> float:
    s = line.strip()
    if not s:
        return 0.0
    if fmt == "jsonl":
        if s.startswith("{") and s.endswith("}"):
            try:
                return 1.0 if isinstance(json.loads(s), dict) else 0.0
            except json.JSONDecodeError:
                return 0.0
        return 0.0
    if fmt == "python_log":
        return 1.0 if (PY_LOG_RE.match(s) or PY_COLON_RE.match(s)) else 0.0
    if fmt == "java_log":
        return (1.0 if m.group("pid") else 0.75) if (m := JAVA_SPRING_RE.match(s)) else 0.0
    if s.startswith("{") or " --- [" in s:
        return 0.0
    score = 0.0
    if m := TS_RE.match(s):
        score += 0.4
        rest = s[m.end():]
        if m_sev := SEV_START_RE.match(rest):
            score += 0.3
            after = rest[m_sev.end():].strip()
            if SVC_BRACKET_RE.match(after) or POS_SVC_RE.match(after) or SVC_KV_RE.search(after):
                score += 0.3
    elif SEV_RE.search(s) and (SVC_BRACKET_RE.search(s) or SVC_KV_RE.search(s)):
        score += 0.6
    return min(score, 1.0)


def _is_continuation(line: str) -> bool:
    s = line.rstrip("\r\n")
    return bool(PY_TB_CONT_RE.match(s) or JAVA_CONT_RE.match(s))


def detect_file_format(
    lines: list[str], filename: str = "", min_confidence: float = 0.4
) -> FormatDetectionResult:
    """Detect log format independently for a single file."""
    sample = [ln for ln in lines if ln.strip() and not _is_continuation(ln)][:50] or [ln for ln in lines if ln.strip()][:50]
    if not sample:
        return FormatDetectionResult("plain_text", 0.0, True, {}, "Empty file")

    scores = {fmt: round(sum(_score_line(fmt, ln) for ln in sample) / len(sample), 4) for fmt in PARSER_REGISTRY}
    ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    best_fmt, best_score = ranked[0]
    second_fmt, second_score = ranked[1]
    ambiguous = best_score < min_confidence or (second_score > 0.3 and (best_score - second_score) < 0.1)
    reason = f"best={best_fmt}({best_score})"
    if ambiguous:
        reason = f"Low confidence or ambiguous ({best_fmt}={best_score}, {second_fmt}={second_score})"
        logger.warning("Ambiguous/low-confidence format for file=%s: %s", filename, reason)
    return FormatDetectionResult(best_fmt if best_score >= min_confidence else "plain_text", best_score, ambiguous, scores, reason)


def parse_line(raw: str, source_file: str, line_number: int) -> dict:
    best_fmt = max(PARSER_REGISTRY, key=lambda fmt: _score_line(fmt, raw))
    return PARSER_REGISTRY[best_fmt](raw, source_file, line_number)


def parse_file_lines(lines: list[str], source_file: str) -> tuple[list[dict], FormatDetectionResult]:
    detection = detect_file_format(lines, filename=source_file)
    primary = PARSER_REGISTRY[detection.format_name]
    records: list[dict] = []

    for idx, raw_line in enumerate(lines, start=1):
        if not raw_line.strip():
            continue
        stripped = raw_line.rstrip("\r\n")
        if records and _is_continuation(stripped) and _score_line(detection.format_name, stripped) == 0.0:
            records[-1]["raw"] = f"{records[-1]['raw']}\n{stripped}"
            records[-1]["end_line_number"] = idx
            continue
        rec = primary(raw_line, source_file, idx)
        if rec["parse_status"] == "unparsed":
            for alt_fmt, alt_fn in PARSER_REGISTRY.items():
                if alt_fmt != detection.format_name and _score_line(alt_fmt, stripped) >= 0.7:
                    rec = alt_fn(raw_line, source_file, idx)
                    break
        records.append(rec)
    return records, detection


def parse_files(file_paths: list[str | Path]) -> list[dict]:
    records, _ = parse_files_with_metadata(file_paths)
    return records


def parse_files_with_metadata(
    file_paths: list[str | Path | tuple[str | Path, str]]
) -> tuple[list[dict], dict[str, dict]]:
    all_records: list[dict] = []
    file_metadata: dict[str, dict] = {}
    for idx, item in enumerate(file_paths, start=1):
        path, display_name = (Path(item[0]), item[1]) if isinstance(item, tuple) else (Path(item), Path(item).name)
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        recs, det = parse_file_lines(lines, display_name)
        all_records.extend(recs)
        meta_key = display_name if display_name not in file_metadata else f"{display_name}#{idx}"
        file_metadata[meta_key] = {
            "detected_format": det.format_name, "confidence": det.confidence, "ambiguous": det.ambiguous,
            "reason": det.reason, "total_lines": len(lines), "non_empty_records": len(recs),
            "parsed_records": sum(1 for r in recs if r["parse_status"] == "parsed"),
            "partial_records": sum(1 for r in recs if r["parse_status"] == "partial"),
            "unparsed_records": sum(1 for r in recs if r["parse_status"] == "unparsed"),
        }
    return all_records, file_metadata
