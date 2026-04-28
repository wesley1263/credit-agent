from datetime import datetime

import pytest

from app.agents.orchestrator import _parse_agents, route_to_specialists
from app.agents.researcher import AgentState
from app.schemas.models import (
    AnalyzeRequest,
    CreditAnalysis,
    DocumentChunk,
    RiskLevel,
    RunStatus,
)


# ── Schemas originais ──────────────────────────────────────────────────────────

def test_schemas_valid_credit_analysis():
    analysis = CreditAnalysis(
        risk_score=75,
        risk_level=RiskLevel.HIGH,
        recommendation="Acionar garantia imobiliária imediatamente.",
        justification="Devedor com 210 dias de inadimplência e múltiplas execuções em andamento.",
        key_findings=["3 protestos ativos", "score 280/1000"],
        source_chunks=[DocumentChunk(text="Art. 3", source="contrato.pdf", score=0.92)],
        requires_human_review=True,
        confidence=0.85,
    )
    assert analysis.risk_score == 75
    assert analysis.risk_level == RiskLevel.HIGH


def test_schemas_invalid_credit_analysis():
    with pytest.raises(Exception):
        CreditAnalysis(
            risk_score=150,
            risk_level=RiskLevel.LOW,
            recommendation="ok",
            justification="ok",
            key_findings=[],
            source_chunks=[],
            requires_human_review=False,
            confidence=0.5,
        )


def test_risk_level_enum():
    assert set(RiskLevel) == {RiskLevel.LOW, RiskLevel.MEDIUM, RiskLevel.HIGH, RiskLevel.CRITICAL}
    assert RiskLevel.LOW.value == "low"
    assert RiskLevel.CRITICAL.value == "critical"


def test_run_status_nullable_result():
    run = RunStatus(run_id="abc-123", status="pending", created_at=datetime.utcnow())
    assert run.result is None
    assert run.error is None


# ── AgentState — novo contrato de estado ───────────────────────────────────────

def test_agent_state_legacy_fields():
    state: AgentState = {
        "query": "taxa de juros?",
        "agents_to_invoke": [],
        "contract_chunks": [],
        "contract_analysis": "",
        "judicial_chunks": [],
        "judicial_analysis": "",
        "result": {},
        "error": "",
    }
    assert state["query"] == "taxa de juros?"
    assert state["result"] == {}


def test_agent_state_new_specialist_fields():
    state: AgentState = {
        "query": "qual o valor da execução?",
        "agents_to_invoke": ["contract", "judicial"],
        "contract_chunks": [DocumentChunk(text="Art. 1", source="contrato.pdf", score=0.9)],
        "contract_analysis": "Contrato prevê juros de 2% ao mês.",
        "judicial_chunks": [DocumentChunk(text="Penhora deferida", source="processo.pdf", score=0.88)],
        "judicial_analysis": "Execução no valor de R$ 180k com penhora.",
        "result": {},
        "error": "",
    }
    assert state["agents_to_invoke"] == ["contract", "judicial"]
    assert len(state["contract_chunks"]) == 1
    assert "2%" in state["contract_analysis"]
    assert len(state["judicial_chunks"]) == 1


# ── _parse_agents — parsing do roteamento LLM ─────────────────────────────────

def test_parse_agents_both():
    result = _parse_agents('{"agents": ["contract", "judicial"]}')
    assert result == ["contract", "judicial"]


def test_parse_agents_contract_only():
    result = _parse_agents('{"agents": ["contract"]}')
    assert result == ["contract"]


def test_parse_agents_judicial_only():
    result = _parse_agents('{"agents": ["judicial"]}')
    assert result == ["judicial"]


def test_parse_agents_invalid_json_falls_back_to_both():
    result = _parse_agents("isso não é json")
    assert result == ["contract", "judicial"]


def test_parse_agents_unknown_agent_filtered_out():
    result = _parse_agents('{"agents": ["contract", "unknown_agent"]}')
    assert result == ["contract"]


def test_parse_agents_empty_list_falls_back_to_both():
    result = _parse_agents('{"agents": []}')
    assert result == ["contract", "judicial"]


def test_parse_agents_missing_key_falls_back_to_both():
    result = _parse_agents('{"other_key": "value"}')
    assert result == ["contract", "judicial"]


# ── route_to_specialists — despacho paralelo com Send ─────────────────────────

def _make_state(agents: list[str]) -> AgentState:
    return {
        "query": "test",
        "agents_to_invoke": agents,
        "contract_chunks": [],
        "contract_analysis": "",
        "judicial_chunks": [],
        "judicial_analysis": "",
        "result": {},
        "error": "",
    }


def test_route_dispatches_contract_only():
    sends = route_to_specialists(_make_state(["contract"]))
    assert len(sends) == 1
    assert sends[0].node == "contract_agent"


def test_route_dispatches_judicial_only():
    sends = route_to_specialists(_make_state(["judicial"]))
    assert len(sends) == 1
    assert sends[0].node == "judicial_agent"


def test_route_dispatches_both_in_parallel():
    sends = route_to_specialists(_make_state(["contract", "judicial"]))
    assert len(sends) == 2
    nodes = {s.node for s in sends}
    assert nodes == {"contract_agent", "judicial_agent"}


def test_route_fallback_on_empty_agents():
    sends = route_to_specialists(_make_state([]))
    assert len(sends) == 2
    nodes = {s.node for s in sends}
    assert nodes == {"contract_agent", "judicial_agent"}
