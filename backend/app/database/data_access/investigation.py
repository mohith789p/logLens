from sqlalchemy.orm import Session

from app.database.models import EventGroup, Investigation, LogEntry


def list_user_investigations(db: Session, user_id: str) -> list[Investigation]:
    return (
        db.query(Investigation)
        .filter(Investigation.user_id == user_id)
        .order_by(Investigation.created_at.desc())
        .all()
    )


def get_user_investigation(
    db: Session, investigation_id: str, user_id: str
) -> Investigation | None:
    return (
        db.query(Investigation)
        .filter(Investigation.id == investigation_id, Investigation.user_id == user_id)
        .first()
    )


def create_investigation(db: Session, user_id: str, title: str) -> Investigation:
    inv = Investigation(user_id=user_id, title=title)
    db.add(inv)
    db.commit()
    db.refresh(inv)
    return inv


def save_preprocessing_results(db: Session, inv: Investigation, prep: dict) -> None:
    """Persist parsed log entries, event groups, and advance investigation status."""
    for rec in prep["records"]:
        db.add(
            LogEntry(
                investigation_id=inv.id,
                timestamp=rec.get("timestamp"),
                severity=rec["severity"],
                service=rec["service"],
                message=rec["message"],
                request_id=rec.get("request_id"),
                source_file=rec["source_file"],
                line_number=rec["line_number"],
                end_line_number=rec.get("end_line_number"),
                log_format=rec.get("log_format"),
                parse_status=rec.get("parse_status"),
                metadata_origin=rec.get("metadata_origin"),
                raw=rec["raw"],
            )
        )
    for grp in prep["groups"]:
        db.add(EventGroup(investigation_id=inv.id, **grp))
    inv.status = "investigating"
    db.commit()
