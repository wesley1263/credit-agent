import structlog
from langchain_openai import ChatOpenAI

from app.core.config import get_settings
from app.schemas.models import DocumentChunk

logger = structlog.get_logger()


def _build_context(chunks: list[DocumentChunk]) -> str:
    return "\n\n".join(
        f"[Fonte: {c.source} | Score: {c.score}]\n{c.text}" for c in chunks
    )


async def analyze_with_context(
    query: str,
    chunks: list[DocumentChunk],
    system_prompt: str,
) -> str:
    """Helper compartilhado pelos agentes especialistas."""
    settings = get_settings()
    llm = ChatOpenAI(
        model=settings.openai_chat_model,
        temperature=0.1,
        openai_api_key=settings.openai_api_key,
    )
    context = _build_context(chunks)
    response = await llm.ainvoke([
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": f"Consulta: {query}\n\nDocumentos relevantes:\n{context}"},
    ])
    return response.content
