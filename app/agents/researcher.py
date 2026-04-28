from typing import TypedDict

import structlog

from app.rag.indexer import query_documents
from app.schemas.models import DocumentChunk

logger = structlog.get_logger()


class AgentState(TypedDict):
    query: str
    chunks: list[DocumentChunk]
    analysis: str
    result: dict
    error: str


async def researcher_node(state: AgentState) -> dict:
    logger.info("researcher_node_start", query=state["query"])
    chunks = query_documents(state["query"])
    logger.info("researcher_node_done", chunks_found=len(chunks))
    return {"chunks": chunks}
