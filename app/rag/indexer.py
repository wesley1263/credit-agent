import chromadb
import structlog
from langchain_community.document_loaders import PyPDFLoader
from langchain_openai import OpenAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.core.config import get_settings
from app.schemas.models import DocumentChunk

logger = structlog.get_logger()

LEGAL_SEPARATORS = [
    "\nArt.",
    "\n§",
    "\nCláusula",
    "\nSEÇÃO",
    "\nCONSIDERANDO",
    "\nRESOLVE",
    "\n\n",
    "\n",
    " ",
]


def get_chroma_collection():
    settings = get_settings()
    client = chromadb.HttpClient(host=settings.chroma_host, port=settings.chroma_port)
    return client.get_or_create_collection(
        name=settings.chroma_collection,
        metadata={"hnsw:space": "cosine"},
    )


def _get_embeddings():
    settings = get_settings()
    return OpenAIEmbeddings(
        model=settings.openai_embedding_model,
        openai_api_key=settings.openai_api_key,
    )


def index_document(pdf_path: str, metadata: dict = {}) -> int:
    """Retorna o número de chunks gerados e indexados."""
    loader = PyPDFLoader(pdf_path)
    pages = loader.load()

    splitter = RecursiveCharacterTextSplitter(
        separators=LEGAL_SEPARATORS,
        chunk_size=800, # tamanho máximo de cada chunk em caracteres
        chunk_overlap=100, # quantos caracteres do chunk anterior se repetem no próximo
    )
    chunks = splitter.split_documents(pages)

    if not chunks:
        return 0

    embeddings_model = _get_embeddings()
    texts = [c.page_content for c in chunks]
    embeddings = embeddings_model.embed_documents(texts)

    collection = get_chroma_collection()
    ids = [f"{pdf_path}_{i}" for i in range(len(chunks))]
    metadatas = [{**c.metadata, **metadata, "source": pdf_path} for c in chunks]

    collection.add(ids=ids, embeddings=embeddings, documents=texts, metadatas=metadatas)
    logger.info("document_indexed", path=pdf_path, chunks=len(chunks))
    return len(chunks)


def query_documents(
    query_text: str,
    n_results: int = 4,
    where: dict | None = None,
) -> list[DocumentChunk]:
    embeddings_model = _get_embeddings()
    query_embedding = embeddings_model.embed_query(query_text)

    collection = get_chroma_collection()
    query_kwargs: dict = {
        "query_embeddings": [query_embedding],
        "n_results": n_results,
        "include": ["documents", "metadatas", "distances"],
    }
    if where:
        query_kwargs["where"] = where

    results = collection.query(**query_kwargs)

    chunks = []
    for text, meta, distance in zip(
        results["documents"][0],
        results["metadatas"][0],
        results["distances"][0],
    ):
        chunks.append(
            DocumentChunk(
                text=text,
                source=meta.get("source", "unknown"),
                score=round(1 - distance, 4),
            )
        )
    return chunks
