# CreditAgent

Sistema multi-agente de análise de crédito estressado construído com LangGraph, FastAPI e ChromaDB.
Projeto demo para entrevista técnica demonstrando arquitetura agêntica end-to-end.

## Arquitetura

```
POST /api/v1/analyze
        │
        ▼
  Orchestrator Node  ← LLM decide quais especialistas invocar
        │
        │  Send API (paralelo)
        ├──► ContractAgent  → RAG filtrado (tipo=contrato) → análise contratual
        │
        └──► JudicialAgent  → RAG filtrado (tipo=processo) → análise judicial
                    │
                    └──────────────── fan-in (aguarda ambos) ──────────────────┐
                                                                               ▼
                                                                        ReportAgent
                                                                     (consolida + Pydantic)
                                                                               │
                                                              ┌────────────────┴────────────────┐
                                                              ▼                                 ▼
                                                 GET /api/v1/analyze/{run_id}        SQLite (creditagent.db)
                                                                                               │
                                                                                               ▼
                                                                                  GET /api/v1/analyses
```

## Stack

| Tecnologia | Justificativa |
|---|---|
| **LangGraph** | Orquestração com estado tipado, roteamento dinâmico via LLM e execução paralela com Send API |
| **ChromaDB** | Vector store local via Docker com suporte a filtros de metadata por tipo de documento |
| **SQLite + aiosqlite** | Persistência leve e assíncrona do histórico de análises, sem dependência externa |
| **pydantic-settings** | Settings type-safe com validação automática de variáveis de ambiente |
| **structlog** | Logging estruturado em JSON, essencial para observabilidade |
| **LangSmith** | Tracing automático do grafo — mostra os agentes paralelos e o fan-in visualmente |
| **Poetry** | Gerenciamento de dependências com lock determinístico |

## Como rodar

### Pré-requisitos

- Python 3.11+
- Docker
- Poetry
- Conta OpenAI (para embeddings e LLM)
- Conta LangSmith (opcional, para tracing)

### Setup

```bash
# Instalar dependências
make install-dev

# Configurar variáveis de ambiente
cp .env.example .env
# Editar .env com suas chaves de API
```

### Infraestrutura

```bash
make infra
```

Sobe dois serviços:

| Serviço | URL | Descrição |
|---|---|---|
| ChromaDB | `http://localhost:8001` | Vector store |
| chromadb-admin | `http://localhost:3001` | UI para inspecionar collections e chunks |

**Acessar o chromadb-admin:** abra `http://localhost:3001` e use a connection string
`http://chromadb:8000` (hostname interno do Docker). `localhost` não funciona porque a
requisição parte de dentro do container.

### Indexar documentos

```bash
make generate-docs   # gera os 3 PDFs fictícios em data/sample_docs/
make ingest          # indexa os chunks no ChromaDB
```

### Rodar a API

```bash
make dev   # http://localhost:8000  — hot-reload ativo
```

O banco SQLite (`creditagent.db`) é criado automaticamente na raiz na primeira inicialização.

### Testar

```bash
make test
```

## Referência de comandos

```bash
make install        # dependências de produção apenas
make install-dev    # todas as dependências (inclui black, flake8, isort, pytest)
make dev            # API com hot-reload na porta 8000
make infra          # sobe ChromaDB + chromadb-admin
make infra-down     # para os containers
make infra-reset    # reinicia containers e limpa volume do ChromaDB
make format         # isort + black
make lint           # flake8
make check          # format + lint
make test           # pytest -v
make generate-docs  # gera PDFs de teste
make ingest         # indexa PDFs no ChromaDB
make clean          # remove __pycache__ e .pytest_cache
```

## Endpoints da API

| Método | Path | Status | Descrição |
|---|---|---|---|
| `POST` | `/api/v1/analyze` | 202 | Cria análise assíncrona, retorna `run_id` |
| `GET` | `/api/v1/analyze/{run_id}` | 200/404 | Consulta status e resultado |
| `GET` | `/api/v1/analyses` | 200 | Lista histórico completo (para dashboard) |
| `GET` | `/api/v1/health` | 200 | Health check |

## Exemplo de request/response

**POST /api/v1/analyze**
```json
{"query": "qual a taxa de juros em caso de inadimplência?"}
```

**GET /api/v1/analyze/{run_id}** (após completar)
```json
{
  "run_id": "550e8400-e29b-41d4-a716-446655440000",
  "query": "qual a taxa de juros em caso de inadimplência?",
  "status": "completed",
  "created_at": "2024-01-15T10:30:00+00:00",
  "result": {
    "risk_score": 75,
    "risk_level": "high",
    "recommendation": "Acionar garantia imobiliária prioritariamente.",
    "justification": "Contrato prevê juros de mora de 2% ao mês e multa de 10%...",
    "key_findings": ["Juros de mora: 2% ao mês", "Multa contratual: 10%"],
    "source_chunks": [{"text": "Art. 3 - Juros de mora...", "source": "contrato_001.pdf", "score": 0.94}],
    "requires_human_review": true,
    "confidence": 0.87
  },
  "error": null
}
```

**GET /api/v1/analyses** (histórico para dashboard)
```json
[
  {
    "run_id": "550e8400-...",
    "query": "qual a taxa de juros em caso de inadimplência?",
    "status": "completed",
    "created_at": "2024-01-15T10:30:00+00:00",
    "result": { "risk_score": 75, "risk_level": "high", ... },
    "error": null
  }
]
```

## Persistência

Cada análise é salva no SQLite (`creditagent.db`) em todas as transições de status
(`pending → running → completed/failed`). Isso permite:

- Recuperar resultados após restart da API (o dict in-memory é perdido, o SQLite não)
- Alimentar um dashboard com o histórico via `GET /api/v1/analyses`

O arquivo `creditagent.db` fica na raiz do projeto e deve ser adicionado ao `.gitignore`.

## Observabilidade

Com `LANGCHAIN_TRACING_V2=true` e `LANGCHAIN_API_KEY` configurados, cada invocação do grafo
aparece automaticamente em [smith.langchain.com](https://smith.langchain.com) no projeto
`credit-agent-demo`. O trace mostra os 3 nós (researcher → analyzer → reviewer), latência
de cada nó, tokens consumidos e o estado completo do grafo em cada etapa.

## Decisões técnicas

**Roteamento dinâmico via LLM:** O `orchestrator_node` chama o LLM para decidir quais
especialistas invocar com base na query — contratos, processos judiciais ou ambos. Isso
evita processamento desnecessário e demonstra tomada de decisão autônoma do agente.

**Execução paralela com Send API:** `ContractAgent` e `JudicialAgent` rodam em paralelo via
`Send` do LangGraph, reduzindo latência pela metade quando ambos são necessários. O
`ReportAgent` só executa após o fan-in (ambos concluídos). O LangSmith exibe isso como dois
nós simultâneos no trace — visualmente marcante para demonstração.

**RAG filtrado por tipo de documento:** Cada agente especialista filtra o ChromaDB com
`where={"tipo": "contrato"}` ou `where={"tipo": "processo"}`, evitando ruído cruzado entre
os tipos de documento e melhorando a precisão das análises especializadas.

**LangGraph vs chains imperativas:** O StateGraph força separação de responsabilidades —
cada nó recebe e retorna apenas um diff do estado, tornando o fluxo auditável e rastreável
pelo LangSmith. Chains imperativas tornariam o paralelismo e o roteamento condicional
significativamente mais complexos.

**Chunking estrutural vs tamanho fixo:** Documentos jurídicos têm delimitadores semânticos
naturais (`Art.`, `Cláusula`, `§`). Respeitar esses separadores evita que um chunk corte no
meio de um artigo, melhorando a precisão do RAG sem aumentar o overlap necessário.

**Padrão assíncrono run_id + polling:** Análises com LLM podem levar 10-30 segundos.
O padrão 202 Accepted + polling desacopla a criação do resultado, evita timeouts de HTTP e
permite ao cliente exibir progresso.

**SQLite para persistência:** Mantém o in-memory dict para polling rápido durante a execução
e persiste no SQLite a cada transição de status. Sem ORM, sem migrations — `aiosqlite` direto
com `INSERT OR REPLACE`. Substituível por PostgreSQL sem mudar a interface pública.
