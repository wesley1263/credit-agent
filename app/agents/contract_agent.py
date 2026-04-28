import structlog

from app.agents.analyzer import analyze_with_context
from app.agents.researcher import AgentState
from app.rag.indexer import query_documents

logger = structlog.get_logger()

_SYSTEM_PROMPT = (
    "Você é um especialista em análise de contratos de crédito estressado. "
    "Analise os trechos de contratos fornecidos focando em: valor da dívida, "
    "juros de mora, multas contratuais, garantias, prazos e cláusulas de inadimplência. "
    "Fundamente sua análise EXCLUSIVAMENTE no conteúdo dos trechos. Nunca invente dados. "
    "Responda SEMPRE em português do Brasil."
)


async def contract_agent_node(state: AgentState) -> dict:
    logger.info("contract_agent_start", query=state["query"])
    chunks = query_documents(state["query"], where={"tipo": "contrato"})
    logger.info("contract_agent_done", chunks_found=len(chunks))
    analysis = await analyze_with_context(state["query"], chunks, _SYSTEM_PROMPT)
    return {"contract_chunks": chunks, "contract_analysis": analysis}
