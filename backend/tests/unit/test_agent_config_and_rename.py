import logging
from fastapi.testclient import TestClient
import pytest
from pydantic import ValidationError

from app.agents import analysis, investigation, llm as llm_mod, resolution
from app.core import config, security
from app.workflows import nodes
from app.workflows.investigation import build_investigation_graph
from app.main import app
from app.schemas.agents import AnalysisOutput, InvestigationOutput, ResolutionOutput

MODEL_ENV_KEYS = (
    "LLM_MODEL",
    "LLM_ANALYSIS_MODEL",
    "LLM_INVESTIGATION_MODEL",
    "LLM_RESOLUTION_MODEL",
)


def _clear_model_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in MODEL_ENV_KEYS:
        monkeypatch.delenv(key, raising=False)


@pytest.mark.parametrize(
    ("attr", "override_key", "expected_default"),
    [
        ("llm_analysis_model", "LLM_ANALYSIS_MODEL", "openai/gpt-oss-20b"),
        ("llm_investigation_model", "LLM_INVESTIGATION_MODEL", "openai/gpt-oss-120b"),
        ("llm_resolution_model", "LLM_RESOLUTION_MODEL", "qwen/qwen3.8-27b"),
    ],
)
def test_agent_model_precedence(
    monkeypatch: pytest.MonkeyPatch, attr: str, override_key: str, expected_default: str
):
    _clear_model_env(monkeypatch)
    assert getattr(config.Settings(), attr) == expected_default

    monkeypatch.setenv("LLM_MODEL", "global/model-v1")
    assert getattr(config.Settings(), attr) == "global/model-v1"

    monkeypatch.setenv(override_key, "override/model-v2")
    assert getattr(config.Settings(), attr) == "override/model-v2"


def test_evidence_budget_configuration(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("ANALYSIS_EVIDENCE_BUDGET", raising=False)
    monkeypatch.delenv("INVESTIGATION_EVIDENCE_BUDGET", raising=False)
    defaults = config.Settings()
    assert defaults.analysis_evidence_budget == 30
    assert defaults.investigation_evidence_budget == 30

    monkeypatch.setenv("ANALYSIS_EVIDENCE_BUDGET", "45")
    monkeypatch.setenv("INVESTIGATION_EVIDENCE_BUDGET", "60")
    custom = config.Settings()
    assert custom.analysis_evidence_budget == 45
    assert custom.investigation_evidence_budget == 60


def test_raw_and_payload_budget_configuration(monkeypatch: pytest.MonkeyPatch):
    for k in ("INVESTIGATION_GROUP_BUDGET", "MAX_RECORD_RAW_CHARS", "MAX_LLM_PAYLOAD_CHARS"):
        monkeypatch.delenv(k, raising=False)
    defaults = config.Settings()
    assert not hasattr(defaults, "group_budget")
    assert defaults.investigation_group_budget == 12
    assert defaults.max_record_raw_chars == 250
    assert defaults.max_llm_payload_chars == 14000

    monkeypatch.setenv("INVESTIGATION_GROUP_BUDGET", "16")
    monkeypatch.setenv("MAX_RECORD_RAW_CHARS", "180")
    monkeypatch.setenv("MAX_LLM_PAYLOAD_CHARS", "12000")
    custom = config.Settings()
    assert custom.investigation_group_budget == 16
    assert custom.max_record_raw_chars == 180
    assert custom.max_llm_payload_chars == 12000


def test_renamed_agents_schemas_and_graph_registration():
    assert hasattr(analysis, "run_analysis")
    assert hasattr(investigation, "run_investigation")
    assert hasattr(resolution, "run_resolution")
    assert nodes.run_analysis is analysis.run_analysis
    assert nodes.run_investigation is investigation.run_investigation
    assert nodes.run_resolution is resolution.run_resolution

    compiled = build_investigation_graph()
    graph_repr = compiled.get_graph()
    node_names = set(graph_repr.nodes.keys())

    assert node_names == {
        "__start__",
        "analysis",
        "investigation",
        "retrieve",
        "validate",
        "resolution",
        "build_report",
        "__end__",
    }

    edges = {(e.source, e.target) for e in graph_repr.edges}
    assert ("__start__", "analysis") in edges
    assert ("analysis", "investigation") in edges
    assert ("investigation", "retrieve") in edges
    assert ("investigation", "validate") in edges
    assert ("retrieve", "investigation") in edges
    assert ("validate", "resolution") in edges
    assert ("resolution", "build_report") in edges
    assert ("build_report", "__end__") in edges


def test_schemas_validate_and_reject_invalid_enums():
    ok = AnalysisOutput(incident_category="db_pool", severity="HIGH")
    assert ok.severity == "HIGH"
    with pytest.raises(ValidationError):
        AnalysisOutput(incident_category="db_pool", severity="INVALID")  # type: ignore[arg-type]

    inv_ok = InvestigationOutput(summary="ok", evidence_sufficient=True)
    assert inv_ok.evidence_sufficient is True

    res_ok = ResolutionOutput(short_term_actions=[{"action": "Restart", "reason": "Recover", "priority": "HIGH"}])
    assert res_ok.short_term_actions[0].priority == "HIGH"


def test_structured_output_no_fallback_and_safe_diagnostics(monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture):
    class _FakeBadRequest(Exception):
        def __init__(self):
            super().__init__("Error code: 400 - Failed to generate JSON.")
            self.status_code = 400
            self.body = {
                "message": "Failed to generate JSON with token gsk_secret_token_123456789.",
                "code": "json_validate_failed",
            }

    seen_calls: list[tuple[str, bool | None]] = []

    class _FakeChain:
        def invoke(self, _messages):
            raise _FakeBadRequest()

    class _FakeLlm:
        def with_structured_output(self, schema, strict=None):
            seen_calls.append((schema.__name__, strict))
            return _FakeChain()

    monkeypatch.setattr(
        config,
        "settings",
        config.Settings(llm_base_url="https://api.groq.com/openai/v1", llm_api_key="gsk_super_secret_key_value"),
    )
    monkeypatch.setattr(llm_mod, "get_llm", lambda model=None: _FakeLlm())

    with caplog.at_level(logging.ERROR, logger="app.agents.llm"):
        with pytest.raises(_FakeBadRequest):
            llm_mod.invoke_structured(
                AnalysisOutput,
                "SYSTEM_PROMPT_SENTINEL",
                {"raw": "SENSITIVE_LOG_PAYLOAD"},
                model="openai/gpt-oss-120b",
                max_retries=2,
                agent_name="Analysis Agent",
            )

    assert seen_calls == [("AnalysisOutput", True)]
    assert "agent=Analysis Agent" in caplog.text
    assert "model=openai/gpt-oss-120b" in caplog.text
    assert "provider=groq" in caplog.text
    assert "method=json_schema" in caplog.text
    assert "status_code=400" in caplog.text
    assert "error_code=json_validate_failed" in caplog.text
    assert "gsk_super_secret_key_value" not in caplog.text
    assert "gsk_secret_token_123456789" not in caplog.text
    assert "SYSTEM_PROMPT_SENTINEL" not in caplog.text
    assert "SENSITIVE_LOG_PAYLOAD" not in caplog.text


def test_jwt_secret_validation_and_startup_enforcement(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("JWT_SECRET", raising=False)
    assert config.Settings().jwt_secret == ""

    with pytest.raises(ValueError, match="JWT_SECRET"):
        config.validate_jwt_secret("", "HS256")

    with pytest.raises(ValueError, match="32 bytes"):
        config.validate_jwt_secret("short-secret-23-bytes!", "HS256")

    valid_secret = "a" * 32
    config.validate_jwt_secret(valid_secret, "HS256")

    monkeypatch.setattr(config, "settings", config.Settings(jwt_secret="too-short"))
    with pytest.raises(ValueError, match="32 bytes"):
        with TestClient(app):
            pass
    with pytest.raises(ValueError, match="32 bytes"):
        security.create_access_token("user-1")

    monkeypatch.setattr(config, "settings", config.Settings(jwt_secret=valid_secret))
    token = security.create_access_token("user-1")
    assert isinstance(token, str) and len(token) > 0
