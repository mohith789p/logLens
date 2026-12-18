from langgraph.graph import END, StateGraph

from app.workflows.nodes import (
    analysis_node,
    build_report_node,
    investigation_node,
    resolution_node,
    retrieve_evidence_node,
    validate_evidence_node,
)
from app.workflows.routing import route_evidence
from app.workflows.state import InvestigationState


def build_investigation_graph():
    graph = StateGraph(InvestigationState)
    graph.add_node("analysis", analysis_node)
    graph.add_node("investigation", investigation_node)
    graph.add_node("retrieve", retrieve_evidence_node)
    graph.add_node("validate", validate_evidence_node)
    graph.add_node("resolution", resolution_node)
    graph.add_node("build_report", build_report_node)

    graph.set_entry_point("analysis")
    graph.add_edge("analysis", "investigation")
    graph.add_conditional_edges(
        "investigation",
        route_evidence,
        {"retrieve": "retrieve", "validate": "validate"},
    )
    graph.add_edge("retrieve", "investigation")
    graph.add_edge("validate", "resolution")
    graph.add_edge("resolution", "build_report")
    graph.add_edge("build_report", END)
    return graph.compile()
