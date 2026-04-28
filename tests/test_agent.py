from datetime import datetime

import pytest

from app.agents.researcher import AgentState
from app.schemas.models import (AnalyzeRequest, CreditAnalysis, DocumentChunk,
                                RiskLevel, RunStatus)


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
            risk_score=150,  # inválido: > 100
            risk_level=RiskLevel.LOW,
            recommendation="ok",
            justification="ok",
            key_findings=[],  # inválido: min_length=1
            source_chunks=[],
            requires_human_review=False,
            confidence=0.5,
        )


def test_risk_level_enum():
    assert set(RiskLevel) == {
        RiskLevel.LOW,
        RiskLevel.MEDIUM,
        RiskLevel.HIGH,
        RiskLevel.CRITICAL,
    }
    assert RiskLevel.LOW.value == "low"
    assert RiskLevel.CRITICAL.value == "critical"


def test_run_status_nullable_result():
    run = RunStatus(run_id="abc-123", status="pending", created_at=datetime.utcnow())
    assert run.result is None
    assert run.error is None


def test_agent_state_initializes():
    state: AgentState = {
        "query": "taxa de juros?",
        "chunks": [],
        "analysis": "",
        "result": {},
        "error": "",
    }
    assert state["query"] == "taxa de juros?"
    assert state["chunks"] == []
    assert state["result"] == {}
