import logging
from sqlalchemy.orm import Session

from app.core.logging import investigation_id_var
from app.database import session as db_session
from app.database.data_access.investigation import save_preprocessing_results
from app.database.data_access.report import upsert_investigation_report
from app.database.models import Investigation
from app.log_processing.pipeline import run_preprocessing
from app.schemas.report import InvestigationReportOut
from app.services.audit_service import record_audit_event, record_preprocessing_audits
from app.workflows.investigation import build_investigation_graph

logger = logging.getLogger(__name__)


def _build_initial_state(investigation_id: str, prep: dict) -> dict:
    return {
        "investigation_id": investigation_id,
        "all_records": prep["records"],
        "log_statistics": prep["statistics"],
        "event_groups": prep["groups"],
        "selected_evidence": prep["selected_evidence"],
        "initial_analysis": {},
        "investigation_findings": {},
        "recommendations": {},
        "evidence_requests": [],
        "retrieved_evidence": [],
        "newly_retrieved_evidence": [],
        "presented_evidence_keys": [],
        "retry_count": 0,
        "evidence_validation": {},
        "evidence_status": "",
        "final_report": {},
        "audit_enabled": True,
    }


def _handle_investigation_failure(
    db: Session, investigation_id: str, stage: str, exc: Exception
) -> None:
    logger.error(
        "Investigation failed stage=%s error=%s",
        stage, exc, exc_info=True,
        extra={"event": "investigation_failed", "stage": stage},
    )
    has_provider_status = isinstance(getattr(exc, "status_code", None), int) or isinstance(
        getattr(getattr(exc, "response", None), "status_code", None), int
    )
    public_error = (
        "Investigation failed due to an upstream model response error. Check server logs for details."
        if has_provider_status
        else str(exc)
    )
    db.rollback()
    inv = db.get(Investigation, investigation_id)
    if inv:
        inv.status = "failed"
        inv.error_message = public_error
        db.commit()
    try:
        record_audit_event(
            investigation_id, "investigation_failed", stage,
            {"status": "failed", "failure_stage": stage, "error": public_error[:500]},
            event_key=f"failed_{stage}",
        )
    except Exception:
        logger.error("Failed to persist failure audit event", exc_info=True)


def run_investigation_job(investigation_id: str) -> None:
    token = investigation_id_var.set(investigation_id)
    db = db_session.SessionLocal()
    stage = "startup"
    try:
        inv = db.get(Investigation, investigation_id)
        if not inv:
            return

        logger.info(
            "Investigation started files=%d", len(inv.files),
            extra={"event": "investigation_started", "stage": stage},
        )
        record_audit_event(
            investigation_id, "investigation_started", stage,
            {"file_count": len(inv.files)}, event_key="investigation_started",
        )

        stage = "preprocessing"
        prep = run_preprocessing(
            [(f.storage_path, f.filename) for f in inv.files],
            investigation_id=investigation_id,
        )
        record_preprocessing_audits(investigation_id, prep)
        save_preprocessing_results(db, inv, prep)

        stage = "graph_execution"
        result = build_investigation_graph().invoke(_build_initial_state(investigation_id, prep))
        validated = InvestigationReportOut.model_validate(result["final_report"])

        stage = "report_persistence"
        report_row = upsert_investigation_report(
            db, inv, validated.model_dump(), validated.severity, validated.incident_category
        )

        logger.info(
            "Investigation completed report_id=%s", report_row.id,
            extra={"event": "investigation_completed", "stage": "completed"},
        )
        record_audit_event(
            investigation_id, "report_persisted", stage,
            {"report_id": report_row.id}, event_key="report_persisted",
        )
        record_audit_event(
            investigation_id, "investigation_completed", "completed",
            {
                "status": "completed",
                "severity": inv.severity,
                "incident_category": inv.incident_category,
                "report_id": report_row.id,
            },
            event_key="investigation_completed",
        )
    except Exception as exc:
        _handle_investigation_failure(db, investigation_id, stage, exc)
    finally:
        db.close()
        investigation_id_var.reset(token)
