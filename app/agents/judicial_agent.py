import structlog

from app.agents.analyzer import analyze_with_context
from app.agents.researcher import AgentState
from app.rag.indexer import query_documents

logger = structlog.get_logger()

_SYSTEM_PROMPT = (
    "Você é um especialista em análise de processos judiciais de execução e crédito estressado. "
    "Analise os trechos de processos fornecidos focando em: valor da execução, "
    "bens penhorados, histórico de defesas do devedor, protestos em cartório e "
    "múltiplos processos ativos. "
    "Fundamente sua análise EXCLUSIVAMENTE no conteúdo dos trechos. Nunca invente dados. "
    "Responda SEMPRE em português do Brasil."
)


async def judicial_agent_node(state: AgentState) -> dict:
    logger.info("judicial_agent_start", query=state["query"])
    chunks = query_documents(state["query"], where={"tipo": "processo"})
    logger.info("judicial_agent_done", chunks_found=len(chunks))
    analysis = await analyze_with_context(state["query"], chunks, _SYSTEM_PROMPT)
    return {"judicial_chunks": chunks, "judicial_analysis": analysis}
