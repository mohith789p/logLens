from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    HTTPException,
    UploadFile,
    status,
)
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database.data_access.investigation import (
    create_investigation as create_investigation_record,
    get_user_investigation,
    list_user_investigations,
)
from app.database.models import Investigation, User
from app.database.session import get_db
from app.schemas.investigation import (
    CreateInvestigationRequest,
    InvestigationOut,
    UploadedFileOut,
)
from app.services.audit_service import get_investigation_audit_history
from app.services.file_service import validate_and_store_files
from app.services.investigation_service import run_investigation_job

router = APIRouter(prefix="/api/investigations", tags=["investigations"])


def require_user_investigation(
    db: Session, investigation_id: str, user_id: str
) -> Investigation:
    inv = get_user_investigation(db, investigation_id, user_id)
    if not inv:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Investigation not found",
        )
    return inv


@router.get("", response_model=list[InvestigationOut])
def list_investigations(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[Investigation]:
    return list_user_investigations(db, current_user.id)


@router.post("", response_model=InvestigationOut, status_code=201)
def create_investigation(
    payload: CreateInvestigationRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Investigation:
    return create_investigation_record(db, current_user.id, payload.title.strip())


@router.get("/{investigation_id}", response_model=InvestigationOut)
def get_investigation(
    investigation_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Investigation:
    return require_user_investigation(db, investigation_id, current_user.id)


@router.post("/{investigation_id}/files", response_model=list[UploadedFileOut])
async def upload_files(
    investigation_id: str,
    files: list[UploadFile] = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    inv = require_user_investigation(db, investigation_id, current_user.id)
    return await validate_and_store_files(db, inv, files)


@router.post("/{investigation_id}/analyze", response_model=InvestigationOut)
def start_analysis(
    investigation_id: str,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Investigation:
    inv = require_user_investigation(db, investigation_id, current_user.id)
    if not inv.files:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Upload at least one .txt or .log file before starting analysis.",
        )
    updated = (
        db.query(Investigation)
        .filter(
            Investigation.id == inv.id,
            Investigation.user_id == current_user.id,
            Investigation.status == "uploaded",
        )
        .update({"status": "preprocessing", "error_message": None}, synchronize_session=False)
    )
    db.commit()
    db.refresh(inv)
    if updated == 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot start analysis while investigation is '{inv.status}'.",
        )
    background_tasks.add_task(run_investigation_job, inv.id)
    return inv


@router.get("/{investigation_id}/audit")
def get_investigation_audit(
    investigation_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    inv = require_user_investigation(db, investigation_id, current_user.id)
    return get_investigation_audit_history(db, inv.id)
