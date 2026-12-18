from sqlalchemy.orm import Session

from app.database.models import Investigation, InvestigationReport


def get_report_by_investigation(
    db: Session, investigation_id: str
) -> InvestigationReport | None:
    return (
        db.query(InvestigationReport)
        .filter(InvestigationReport.investigation_id == investigation_id)
        .first()
    )


def upsert_investigation_report(
    db: Session, inv: Investigation, report_data: dict, severity: str, incident_category: str
) -> InvestigationReport:
    """Create or update the investigation report and mark the investigation completed."""
    existing = get_report_by_investigation(db, inv.id)
    if existing:
        existing.report_data = report_data
        report_row = existing
    else:
        report_row = InvestigationReport(investigation_id=inv.id, report_data=report_data)
        db.add(report_row)

    inv.severity = severity
    inv.incident_category = incident_category
    inv.status = "completed"
    db.commit()
    db.refresh(report_row)
    return report_row
