from app.workflows.state import InvestigationState

MAX_RETRIEVAL_RETRIES = 4


def route_evidence(state: InvestigationState) -> str:
    needs_more = state.get("evidence_status") == "insufficient"
    has_requests = bool(state.get("evidence_requests"))
    under_limit = state.get("retry_count", 0) < MAX_RETRIEVAL_RETRIES
    if needs_more and has_requests and under_limit:
        return "retrieve"
    return "validate"
