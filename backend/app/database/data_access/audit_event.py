from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database.models import InvestigationExecutionEvent


def get_audit_event_by_key(
    db: Session, investigation_id: str, event_key: str
) -> InvestigationExecutionEvent | None:
    return (
        db.query(InvestigationExecutionEvent)
        .filter_by(investigation_id=investigation_id, event_key=event_key)
        .first()
    )


def get_next_audit_seq(db: Session, investigation_id: str) -> int:
    max_seq = (
        db.query(func.max(InvestigationExecutionEvent.seq))
        .filter(InvestigationExecutionEvent.investigation_id == investigation_id)
        .scalar()
    )
    return (max_seq or 0) + 1


def list_audit_events(
    db: Session, investigation_id: str
) -> list[InvestigationExecutionEvent]:
    return (
        db.query(InvestigationExecutionEvent)
        .filter(InvestigationExecutionEvent.investigation_id == investigation_id)
        .order_by(
            InvestigationExecutionEvent.seq.asc(),
            InvestigationExecutionEvent.created_at.asc(),
        )
        .all()
    )
