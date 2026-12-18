import logging
from pathlib import Path
import time

from app.log_processing.aggregation import aggregate_statistics
from app.log_processing.detection import select_initial_evidence_with_stats
from app.log_processing.grouping import group_events
from app.log_processing.normalizer import normalize_records
from app.log_processing.parsers.registry import parse_files_with_metadata

logger = logging.getLogger(__name__)


def run_preprocessing(
    file_paths: list[str | Path | tuple[str | Path, str]],
    investigation_id: str | None = None,
    max_initial_evidence: int = 30,
) -> dict:
    t0 = time.monotonic()
    raw_records, file_metadata = parse_files_with_metadata(file_paths)
    logger.info(
        "Parsing completed files=%d records=%d duration_ms=%d",
        len(file_paths), len(raw_records), int((time.monotonic() - t0) * 1000),
        extra={"event": "parsing_completed", "stage": "parsing"},
    )

    t1 = time.monotonic()
    records = normalize_records(raw_records)
    logger.info(
        "Normalization completed records=%d duration_ms=%d",
        len(records), int((time.monotonic() - t1) * 1000),
        extra={"event": "normalization_completed", "stage": "normalization"},
    )

    t2 = time.monotonic()
    groups = group_events(records)
    statistics = aggregate_statistics(records, groups)
    logger.info(
        "Event grouping completed groups=%d total_occurrences=%d duration_ms=%d",
        len(groups), sum(g["occurrences"] for g in groups), int((time.monotonic() - t2) * 1000),
        extra={"event": "grouping_completed", "stage": "grouping"},
    )

    selected_evidence, selection_stats = select_initial_evidence_with_stats(
        records, max_items=max_initial_evidence
    )
    statistics["file_metadata"] = file_metadata
    statistics["evidence_selection"] = selection_stats

    for fname, meta in file_metadata.items():
        logger.info(
            "File detection & parse summary filename=%s format=%s confidence=%.2f ambiguous=%s total_lines=%d parsed=%d partial=%d unparsed=%d",
            fname, meta["detected_format"], meta["confidence"], meta["ambiguous"],
            meta["total_lines"], meta["parsed_records"], meta["partial_records"], meta["unparsed_records"],
            extra={"event": "file_detection_completed", "stage": "detection"},
        )

    return {
        "records": records,
        "groups": groups,
        "statistics": statistics,
        "selected_evidence": selected_evidence,
        "file_metadata": file_metadata,
        "selection_stats": selection_stats,
    }
