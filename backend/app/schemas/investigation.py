from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class CreateInvestigationRequest(BaseModel):
    title: str = Field(min_length=1, max_length=255)


class UploadedFileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    filename: str
    size_bytes: int
    uploaded_at: datetime


class InvestigationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    status: str
    severity: str | None = None
    incident_category: str | None = None
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime | None = None
    files: list[UploadedFileOut] = []
