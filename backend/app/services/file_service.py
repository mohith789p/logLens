from pathlib import Path
from fastapi import HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.models import Investigation, UploadedFile
from app.storage.file_storage import save_investigation_file

ALLOWED_EXTENSIONS = (".txt", ".log")


async def _read_and_validate_upload(upload: UploadFile) -> tuple[str, bytes]:
    filename = Path(upload.filename or "").name
    if not filename or filename in (".", "..") or not filename.lower().endswith(ALLOWED_EXTENSIONS):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file '{filename}'. Only .txt and .log files are allowed.",
        )

    content = await upload.read()
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File '{filename}' is empty.",
        )
    if len(content) > settings.max_file_size_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File '{filename}' exceeds max size limit.",
        )
    try:
        content.decode("utf-8")
    except UnicodeDecodeError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File '{filename}' must be valid UTF-8 text.",
        )
    return filename, content


async def validate_and_store_files(
    db: Session, investigation: Investigation, files: list[UploadFile]
) -> list[UploadedFile]:
    if investigation.status not in ("created", "uploaded"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot upload files while investigation is '{investigation.status}'.",
        )
    if not files:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one .txt or .log file is required",
        )

    # Validate all uploads before writing to disk so invalid batches leave no orphan files.
    validated_uploads = [await _read_and_validate_upload(upload) for upload in files]

    saved_records: list[UploadedFile] = []
    written_paths: list[Path] = []
    try:
        for filename, content in validated_uploads:
            storage_path = save_investigation_file(investigation.id, filename, content)
            written_paths.append(Path(storage_path))
            record = UploadedFile(
                investigation_id=investigation.id,
                filename=filename,
                storage_path=storage_path,
                size_bytes=len(content),
            )
            db.add(record)
            saved_records.append(record)

        investigation.status = "uploaded"
        db.commit()
    except Exception:
        db.rollback()
        for path in written_paths:
            path.unlink(missing_ok=True)
        raise

    for record in saved_records:
        db.refresh(record)
    return saved_records
