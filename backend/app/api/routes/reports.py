from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.routes.investigations import require_user_investigation
from app.core.security import get_current_user
from app.database.data_access.report import get_report_by_investigation
from app.database.models import User
from app.database.session import get_db
from app.schemas.report import InvestigationReportOut

router = APIRouter(prefix="/api/investigations", tags=["reports"])


@router.get("/{investigation_id}/report", response_model=InvestigationReportOut)
def get_investigation_report(
    investigation_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> InvestigationReportOut:
    require_user_investigation(db, investigation_id, current_user.id)

    report = get_report_by_investigation(db, investigation_id)
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Report not ready yet",
        )
    return InvestigationReportOut.model_validate(report.report_data)
