from typing import TypedDict

from app.schemas.models import DocumentChunk


class AgentState(TypedDict):
    query: str

    # decisão do orchestrator
    agents_to_invoke: list[str]      # ["contract", "judicial"] ou subconjunto

    # resultados por especialista
    contract_chunks: list[DocumentChunk]
    contract_analysis: str
    judicial_chunks: list[DocumentChunk]
    judicial_analysis: str

    # saída final
    result: dict
    error: str
