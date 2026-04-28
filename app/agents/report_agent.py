import json

import structlog
from langchain_openai import ChatOpenAI

from app.agents.researcher import AgentState
from app.core.config import get_settings
from app.schemas.models import CreditAnalysis

logger = structlog.get_logger()


async def report_agent_node(state: AgentState) -> dict:
    logger.info("report_agent_start", agents_used=state.get("agents_to_invoke", []))

    parts = []
    all_chunks = []

    if state.get("contract_analysis"):
        parts.append(f"ANÁLISE CONTRATUAL:\n{state['contract_analysis']}")
        all_chunks.extend(state.get("contract_chunks", []))

    if state.get("judicial_analysis"):
        parts.append(f"ANÁLISE JUDICIAL:\n{state['judicial_analysis']}")
        all_chunks.extend(state.get("judicial_chunks", []))

    if not parts:
        raise ValueError("Nenhuma análise especializada disponível para consolidar.")

    settings = get_settings()
    llm = ChatOpenAI(
        model=settings.openai_chat_model,
        temperature=0,
        openai_api_key=settings.openai_api_key,
    )

    schema = json.dumps(CreditAnalysis.model_json_schema(), ensure_ascii=False, indent=2)
    chunks_json = json.dumps([c.model_dump() for c in all_chunks], ensure_ascii=False)
    combined = "\n\n---\n\n".join(parts)

    prompt = (
        "Consolide as análises especializadas abaixo em um único objeto JSON de risco de crédito.\n\n"
        f"Schema:\n{schema}\n\n"
        f"Análises:\n{combined}\n\n"
        f"Chunks de origem (use em source_chunks):\n{chunks_json}\n\n"
        "IMPORTANTE: todos os campos de texto (recommendation, justification, key_findings) "
        "devem ser escritos em português do Brasil.\n"
        "Retorne APENAS o JSON, sem markdown, sem texto adicional."
    )

    response = await llm.ainvoke([{"role": "user", "content": prompt}])
    parsed = json.loads(response.content)
    credit_analysis = CreditAnalysis(**parsed)

    logger.info(
        "report_agent_done",
        risk_score=credit_analysis.risk_score,
        requires_human_review=credit_analysis.requires_human_review,
    )
    return {"result": credit_analysis.model_dump()}
