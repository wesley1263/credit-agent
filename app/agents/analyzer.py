import structlog
from langchain_openai import ChatOpenAI

from app.agents.researcher import AgentState
from app.core.config import get_settings

logger = structlog.get_logger()

SYSTEM_PROMPT = (
    "Você é um analista especializado em crédito estressado e documentos jurídicos. "
    "Analise os trechos de documentos fornecidos e responda à consulta do usuário. "
    "IMPORTANTE: fundamente sua análise EXCLUSIVAMENTE no conteúdo dos trechos fornecidos. "
    "Nunca invente informações, valores ou fatos que não estejam nos documentos."
)


def _build_context(chunks) -> str:
    parts = []
    for chunk in chunks:
        parts.append(f"[Fonte: {chunk.source} | Score: {chunk.score}]\n{chunk.text}")
    return "\n\n".join(parts)


async def analyzer_node(state: AgentState) -> dict:
    logger.info("analyzer_node_start", chunks=len(state["chunks"]))
    settings = get_settings()
    llm = ChatOpenAI(
        model=settings.openai_chat_model,
        temperature=0.1,
        openai_api_key=settings.openai_api_key,
    )

    context = _build_context(state["chunks"])
    user_message = (
        f"Consulta: {state['query']}\n\n" f"Documentos relevantes:\n{context}"
    )

    response = await llm.ainvoke(
        [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_message},
        ]
    )
    logger.info("analyzer_node_done")
    return {"analysis": response.content}
