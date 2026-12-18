from typing import Literal
from pydantic import BaseModel, Field


class AnalysisOutput(BaseModel):
    incident_category: str
    severity: Literal["CRITICAL", "HIGH", "MEDIUM", "LOW"]
    affected_services: list[str] = Field(default_factory=list)
    initial_observations: list[str] = Field(default_factory=list)
    investigation_targets: list[str] = Field(default_factory=list)


class TimeRange(BaseModel):
    start: str | None = None
    end: str | None = None


class EvidenceRequest(BaseModel):
    target: str = "all"
    keywords: list[str] = Field(default_factory=list)
    time_range: TimeRange | None = None
    request_id: str | None = None
    reason: str


class EvidenceCitationRef(BaseModel):
    source_file: str
    line_number: int
    raw: str = ""


class RootCauseFinding(BaseModel):
    hypothesis: str
    status: Literal["confirmed", "probable", "inconclusive"]
    explanation: str
    supporting_evidence: list[EvidenceCitationRef] = Field(default_factory=list)


class CausalClaimInput(BaseModel):
    description: str = ""
    evidence_directness: Literal["direct", "indirect", "none"] = "none"
    temporal_consistent: bool = True
    supporting_evidence: list[EvidenceCitationRef] = Field(default_factory=list)
    contradictory_evidence: list[EvidenceCitationRef] = Field(default_factory=list)
    alternative_explanations: list[str] = Field(default_factory=list)
    missing_evidence: list[str] = Field(default_factory=list)
    reasoning: str = ""


class InvestigationOutput(BaseModel):
    summary: str
    findings: list[RootCauseFinding] = Field(default_factory=list)
    immediate_mechanism: CausalClaimInput | None = None
    underlying_cause: CausalClaimInput | None = None
    evidence_sufficient: bool
    evidence_requests: list[EvidenceRequest] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


class RecommendationItem(BaseModel):
    action: str
    reason: str
    priority: Literal["HIGH", "MEDIUM", "LOW"] = "MEDIUM"
    prerequisites: list[str] = Field(default_factory=list)


class ResolutionOutput(BaseModel):
    short_term_actions: list[RecommendationItem] = Field(default_factory=list)
    long_term_actions: list[RecommendationItem] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
