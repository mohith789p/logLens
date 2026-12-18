from typing import NotRequired, TypedDict


class InvestigationState(TypedDict):
    investigation_id: str
    all_records: list[dict]
    log_statistics: dict
    event_groups: list[dict]
    selected_evidence: list[dict]
    initial_analysis: dict
    investigation_findings: dict
    recommendations: dict
    evidence_requests: list[dict]
    retrieved_evidence: list[dict]
    newly_retrieved_evidence: NotRequired[list[dict]]
    presented_evidence_keys: NotRequired[list[tuple[str, int]]]
    retry_count: int
    evidence_validation: dict
    evidence_status: str
    final_report: dict
    audit_enabled: NotRequired[bool]
