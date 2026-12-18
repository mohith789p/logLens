"""Incremental audit persistence and chronological audit history retrieval."""

import logging
from typing import Any
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import session as db_session
from app.database.data_access.audit_event import (
    get_audit_event_by_key,
    get_next_audit_seq,
    list_audit_events,
)
from app.database.models import InvestigationExecutionEvent

logger = logging.getLogger(__name__)


class AuditPersistenceError(RuntimeError):
    """Raised when an investigation audit event cannot be persisted."""


def record_audit_event(
    investigation_id: str,
    event_type: str,
    stage: str,
    metadata: dict[str, Any] | None = None,
    *,
    event_key: str | None = None,
) -> dict[str, Any]:
    """Persist one audit event in its own short-lived transaction, idempotently."""
    db = None
    try:
        db = db_session.SessionLocal()
        if event_key:
            existing = get_audit_event_by_key(db, investigation_id, event_key)
            if existing:
                return _to_dict(existing)

        ev = InvestigationExecutionEvent(
            investigation_id=investigation_id,
            seq=get_next_audit_seq(db, investigation_id),
            event_key=event_key,
            event_type=event_type,
            stage=stage,
            metadata_json=dict(metadata or {}),
        )
        db.add(ev)
        db.commit()
        db.refresh(ev)
        return _to_dict(ev)
    except IntegrityError:
        if db is not None:
            db.rollback()
        if db is not None and event_key:
            existing = get_audit_event_by_key(db, investigation_id, event_key)
            if existing:
                return _to_dict(existing)
        logger.error("Audit event integrity error type=%s stage=%s", event_type, stage, exc_info=True)
        raise AuditPersistenceError(f"Failed to persist audit event {event_type}") from None
    except Exception as exc:
        if db is not None:
            db.rollback()
        logger.error("Audit event persistence failed type=%s stage=%s", event_type, stage, exc_info=True)
        raise AuditPersistenceError(f"Failed to persist audit event {event_type}: {exc}") from exc
    finally:
        if db is not None:
            db.close()


def get_investigation_audit_history(db: Session, investigation_id: str) -> list[dict[str, Any]]:
    """Return all execution audit events for an investigation in chronological order."""
    return [_to_dict(r) for r in list_audit_events(db, investigation_id)]


def record_preprocessing_audits(investigation_id: str, prep: dict[str, Any]) -> None:
    """Record the four deterministic preprocessing audit events for an investigation."""
    stats = prep["statistics"]
    by_file = {
        k: {
            "total_lines": v["total_lines"],
            "parsed": v["parsed_records"],
            "partial": v["partial_records"],
            "unparsed": v["unparsed_records"],
            "format": v["detected_format"],
        }
        for k, v in prep["file_metadata"].items()
    }
    record_audit_event(
        investigation_id, "file_detection", "detection",
        {"files": prep["file_metadata"]}, event_key="file_detection",
    )
    record_audit_event(
        investigation_id, "parsing_normalization", "parsing",
        {
            "total_entries": stats["total_entries"],
            "severity_distribution": stats["severity_distribution"],
            "by_file": by_file,
        },
        event_key="parsing_normalization",
    )
    record_audit_event(
        investigation_id, "event_grouping", "grouping",
        {
            "unique_event_groups": stats["unique_event_groups"],
            "total_occurrences": sum(g["occurrences"] for g in prep["groups"]),
        },
        event_key="event_grouping",
    )
    record_audit_event(
        investigation_id, "evidence_selection", "selection",
        prep["selection_stats"], event_key="evidence_selection",
    )


def _to_dict(ev: InvestigationExecutionEvent) -> dict[str, Any]:
    return {
        "id": ev.id,
        "investigation_id": ev.investigation_id,
        "seq": ev.seq,
        "event_key": ev.event_key,
        "event_type": ev.event_type,
        "stage": ev.stage,
        "created_at": ev.created_at.isoformat() if ev.created_at else None,
        "metadata": ev.metadata_json,
    }
