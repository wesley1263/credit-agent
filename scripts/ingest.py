"""Indexa todos os PDFs de data/sample_docs/ no ChromaDB."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pathlib import Path

SAMPLE_DOCS_DIR = Path(__file__).parent.parent / "data" / "sample_docs"


def main() -> None:
    from app.rag.indexer import index_document

    pdfs = list(SAMPLE_DOCS_DIR.glob("*.pdf"))
    if not pdfs:
        print(f"Nenhum PDF encontrado em {SAMPLE_DOCS_DIR}")
        return

    total_chunks = 0
    for pdf_path in pdfs:
        try:
            chunks = index_document(
                str(pdf_path), metadata={"tipo": "contrato", "ano": "2024"}
            )
            print(f"  {pdf_path.name}: {chunks} chunks")
            total_chunks += chunks
        except Exception as exc:
            print(f"  ERRO em {pdf_path.name}: {exc}")

    print(f"\nTotal: {total_chunks} chunks indexados de {len(pdfs)} documento(s)")


if __name__ == "__main__":
    main()
