from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class RiskLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class DocumentChunk(BaseModel):
    text: str
    source: str
    score: float


class CreditAnalysis(BaseModel):
    """Output estruturado do agente — validado pelo Pydantic no reviewer_node."""

    risk_score: int = Field(ge=0, le=100)
    risk_level: RiskLevel
    recommendation: str = Field(min_length=10)
    justification: str = Field(min_length=20)
    key_findings: list[str] = Field(min_length=1)
    source_chunks: list[DocumentChunk]
    requires_human_review: bool
    confidence: float = Field(ge=0.0, le=1.0)


class AnalyzeRequest(BaseModel):
    query: str = Field(min_length=5)
    filters: dict = Field(default_factory=dict)


class RunStatus(BaseModel):
    run_id: str
    query: str = ""
    status: str
    created_at: datetime
    result: Optional[CreditAnalysis] = None
    error: Optional[str] = None
