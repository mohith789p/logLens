from typing import Literal
from pydantic import BaseModel, Field
from app.schemas.agents import EvidenceCitationRef, RecommendationItem, RootCauseFinding

ConfidenceLevel = Literal["HIGH", "MEDIUM", "LOW", "UNKNOWN"]
AssessmentStatus = Literal["CONFIRMED", "PROBABLE", "UNCONFIRMED", "UNKNOWN"]


class ConfidenceAssessment(BaseModel):
    description: str = ""
    confidence: ConfidenceLevel = "UNKNOWN"
    status: AssessmentStatus = "UNKNOWN"
    supporting_evidence: list[EvidenceCitationRef] = Field(default_factory=list)
    contradictory_evidence: list[EvidenceCitationRef] = Field(default_factory=list)
    reasoning: str = ""


class InvestigationReportOut(BaseModel):
    investigation_id: str
    summary: str
    incident_category: str
    severity: str
    affected_services: list[str] = Field(default_factory=list)
    initial_observations: list[str] = Field(default_factory=list)
    root_cause_findings: list[RootCauseFinding] = Field(default_factory=list)
    confidence: str
    immediate_mechanism_assessment: ConfidenceAssessment = Field(
        default_factory=ConfidenceAssessment
    )
    underlying_cause_assessment: ConfidenceAssessment = Field(
        default_factory=ConfidenceAssessment
    )
    limitations: list[str] = Field(default_factory=list)
    short_term_actions: list[RecommendationItem] = Field(default_factory=list)
    long_term_actions: list[RecommendationItem] = Field(default_factory=list)
    created_at: str
