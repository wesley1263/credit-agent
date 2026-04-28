import json

import structlog
from langchain_openai import ChatOpenAI

from app.agents.researcher import AgentState
from app.core.config import get_settings
from app.schemas.models import CreditAnalysis

logger = structlog.get_logger()


async def reviewer_node(state: AgentState) -> dict:
    logger.info("reviewer_node_start")
    settings = get_settings()
    llm = ChatOpenAI(
        model=settings.openai_chat_model,
        temperature=0,
        openai_api_key=settings.openai_api_key,
    )

    schema = json.dumps(
        CreditAnalysis.model_json_schema(), ensure_ascii=False, indent=2
    )
    chunks_json = json.dumps(
        [c.model_dump() for c in state["chunks"]], ensure_ascii=False
    )

    prompt = (
        "Converta a análise de crédito abaixo em um objeto JSON seguindo exatamente o schema fornecido.\n\n"
        f"Schema:\n{schema}\n\n"
        f"Análise:\n{state['analysis']}\n\n"
        f"Chunks de origem (use em source_chunks):\n{chunks_json}\n\n"
        "Retorne APENAS o JSON, sem markdown, sem texto adicional."
    )

    response = await llm.ainvoke([{"role": "user", "content": prompt}])
    parsed = json.loads(response.content)
    credit_analysis = CreditAnalysis(**parsed)

    logger.info(
        "reviewer_node_done",
        risk_score=credit_analysis.risk_score,
        requires_human_review=credit_analysis.requires_human_review,
    )
    return {"result": credit_analysis.model_dump()}
