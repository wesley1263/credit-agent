# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

> Contexto autoritativo para Claude Code. Este arquivo define o projeto, stack, arquitetura e
> todas as decisões técnicas. Leia inteiro antes de qualquer ação.

---

## 1. Objetivo do Projeto

Sistema multi-agente de análise de crédito estressado, construído como **projeto demo para
entrevista técnica**. O objetivo é demonstrar arquitetura agêntica end-to-end com:

- LangGraph (StateGraph com nós especializados)
- RAG pipeline com chunking estrutural para documentos jurídicos
- Structured output com Pydantic
- Observabilidade com LangSmith
- FastAPI assíncrono com padrão run_id + polling
- ChromaDB como vector store local via Docker
- Persistência SQLite para histórico de análises (base para dashboard)

**Prioridades em ordem:** funcionando > legível > completo. Não gere código que não seja
executável. Se algo não for possível, diga antes de escrever.

---

## 2. Stack e Versões

```
Python            3.11+
FastAPI           0.115.0+
uvicorn           0.30.0+  (com [standard])
pydantic-settings 2.3.0+
langchain         0.2.14+
langchain-openai  0.1.22+
langchain-community 0.2.12+
langgraph         0.2.16+
langsmith         0.1.98+
openai            1.40.0+
chromadb          0.5.5+   (cliente e servidor devem ser da mesma série major)
pypdf             4.3.1+
structlog         24.4.0+
httpx             0.27.0+
aiosqlite         0.22.1+  (persistência SQLite assíncrona)
reportlab         4.x      (apenas para gerar docs de teste)
```

**NÃO use:** n8n, LlamaIndex, Haystack, LangServe, Celery, Redis, banco de dados externo.
**NÃO use:** abstrações desnecessárias do LangChain (LLMChain, SequentialChain) — o grafo
LangGraph já é a orquestração. Use LangChain apenas para loaders, splitters e embeddings.

---

## 3. Gerenciamento de Dependências — Poetry

**Poetry é o único gerenciador de dependências do projeto.** Não use `pip install` direto
nem gere `requirements.txt` manualmente.

```bash
poetry install              # instala todas as dependências (main + dev)
poetry install --only main  # apenas produção
poetry add <pacote>         # adiciona nova dependência e atualiza poetry.lock
poetry add <pacote> --group dev  # dependência de desenvolvimento
poetry update <pacote>      # atualiza um pacote específico no lock
poetry run <comando>        # executa no virtualenv gerenciado pelo Poetry
```

O `pyproject.toml` usa `package-mode = false` (aplicação, não biblioteca). O `poetry.lock`
deve sempre ser comitado. Nunca altere versões diretamente no `pyproject.toml` sem rodar
`poetry lock` em seguida.

---

## 4. Comandos — Makefile

Todos os comandos do dia a dia estão no `Makefile`. Use sempre via `make`.

| Comando | O que faz |
|---|---|
| `make install` | `poetry install --only main` |
| `make install-dev` | `poetry install` (main + dev) |
| `make dev` | Sobe a API com hot-reload na porta 8000 |
| `make infra` | Sobe ChromaDB + chromadb-admin via Docker Compose |
| `make infra-down` | Para os containers |
| `make infra-reset` | Para containers, destrói volume e recria (limpa dados do ChromaDB) |
| `make format` | isort + black em `app/`, `scripts/`, `tests/` |
| `make lint` | flake8 |
| `make check` | format + lint |
| `make test` | pytest -v |
| `make generate-docs` | Gera os 3 PDFs de teste em `data/sample_docs/` |
| `make ingest` | Indexa os PDFs no ChromaDB |
| `make clean` | Remove `__pycache__` e `.pytest_cache` |

Para rodar um teste único: `poetry run pytest tests/test_agent.py::test_schemas_valid_credit_analysis -v`

---

## 5. Estrutura de Pastas

```
app/
├── agents/
│   ├── orchestrator.py   # build_graph() + run_analysis() — entry point do agente
│   ├── researcher.py     # AgentState (TypedDict) + researcher_node (RAG)
│   ├── analyzer.py       # analyzer_node (LLM, temperature=0.1)
│   └── reviewer.py       # reviewer_node (structured output, temperature=0)
├── api/
│   └── routes.py         # todos os endpoints + _execute_run (BackgroundTask)
├── db/
│   └── database.py       # SQLite: init_db, upsert_run, fetch_run, fetch_all_runs
├── rag/
│   └── indexer.py        # chunking jurídico + embeddings + ChromaDB
├── schemas/
│   └── models.py         # todos os tipos Pydantic
├── core/
│   └── config.py         # Settings (pydantic-settings) + get_settings()
└── main.py               # FastAPI app + lifespan (init_db) + LangSmith env vars
```

---

## 6. Variáveis de Ambiente

Copiar `.env.example` para `.env`:

```env
OPENAI_API_KEY=sk-proj-...
OPENAI_EMBEDDING_MODEL=text-embedding-3-small
OPENAI_CHAT_MODEL=gpt-4o-mini

LANGCHAIN_TRACING_V2=true
LANGCHAIN_API_KEY=ls__...
LANGCHAIN_PROJECT=credit-agent-demo

CHROMA_HOST=localhost
CHROMA_PORT=8001
CHROMA_COLLECTION=contratos

APP_ENV=development
LOG_LEVEL=INFO
```

- `Settings` em `config.py` usa `pydantic-settings` com `@lru_cache` — nunca instanciar direto
- Todos os módulos obtêm settings via `get_settings()`, nunca `os.environ.get()` direto
- Exceção: `app/main.py` exporta as vars do LangSmith para `os.environ` na inicialização,
  pois o LangChain lê diretamente do ambiente (não via `get_settings()`)

---

## 7. Schemas Pydantic — models.py

```python
class RunStatus(BaseModel):
    run_id:     str
    query:      str = ""   # query original — exibida no dashboard
    status:     str        # pending | running | completed | failed
    created_at: datetime
    result:     Optional[CreditAnalysis] = None
    error:      Optional[str] = None
```

`CreditAnalysis` contém: `risk_score (0-100)`, `risk_level (RiskLevel enum)`,
`recommendation`, `justification`, `key_findings`, `source_chunks`, `requires_human_review`,
`confidence (0.0-1.0)`. Não altere essas assinaturas sem atualizar o reviewer_node e o DB.

---

## 8. Infraestrutura Docker — docker-compose.yml

Dois serviços sobem com `make infra`:

| Serviço | Imagem | Porta host | Descrição |
|---|---|---|---|
| `chromadb` | `chromadb/chroma:latest` | 8001 | Vector store |
| `chromadb-admin` | `fengzhichao/chromadb-admin:latest` | 3001 | UI web para inspecionar collections e chunks |

**Acessar o chromadb-admin:** `http://localhost:3001`
Na tela de login usar obrigatoriamente `http://chromadb:8000` como connection string
(hostname interno do Docker — `localhost` não funciona pois a requisição sai de dentro do container).

```
Chroma Connection string: http://chromadb:8000
Tenant:   default_tenant
Database: default_database
```

`make infra-reset` destrói o volume Docker e recria o ChromaDB do zero (use quando precisar
limpar os dados indexados).

---

## 9. RAG Pipeline — indexer.py

Chunking com separadores jurídicos (`\nArt.`, `\n§`, `\nCláusula`, etc.), `chunk_size=800`,
`chunk_overlap=100`. Score de similaridade: `round(1 - distance, 4)` (ChromaDB retorna
distância cosine). A função pública é `index_document(pdf_path, metadata={}) -> int`.

**Atenção:** o cliente Python e o servidor Docker do ChromaDB devem estar na mesma série
major (ambos 0.x ou ambos 1.x). A API `/api/v1` (0.x) e `/api/v2` (1.x) são incompatíveis.

---

## 9. Agentes LangGraph — orchestrator.py

### Grafo com roteamento dinâmico e execução paralela

```
orchestrator_node  (LLM decide quais especialistas invocar)
       │
       │  route_to_specialists() → list[Send]  (Send API — paralelo)
       ├──► contract_agent   (RAG filtrado: where={"tipo": "contrato"})
       └──► judicial_agent   (RAG filtrado: where={"tipo": "processo"})
                    └──────────────────┘
                           ↓  (fan-in — aguarda ambos)
                     report_agent  →  CreditAnalysis  →  END
```

**Arquivos dos agentes:**

| Arquivo | Responsabilidade |
|---|---|
| `researcher.py` | Define `AgentState` (TypedDict) |
| `analyzer.py` | Helper `analyze_with_context(query, chunks, system_prompt)` — compartilhado |
| `contract_agent.py` | RAG filtrado por `tipo=contrato` + análise contratual |
| `judicial_agent.py` | RAG filtrado por `tipo=processo` + análise judicial |
| `report_agent.py` | Consolida as duas análises em `CreditAnalysis` via structured output |
| `orchestrator.py` | `build_graph()`, `orchestrator_node`, `route_to_specialists`, `run_analysis()` |

**`AgentState`** (TypedDict em `researcher.py`):
```python
query, agents_to_invoke,
contract_chunks, contract_analysis,
judicial_chunks, judicial_analysis,
result, error
```

**Roteamento LLM (`_parse_agents`):** função pura que interpreta o JSON retornado pelo
orchestrator e valida os agentes. Fallback para `["contract", "judicial"]` em caso de JSON
inválido ou lista vazia. Testável sem LLM.

**`route_to_specialists`:** função pura que lê `agents_to_invoke` e retorna `list[Send]`
para despacho paralelo. Fallback para ambos se lista vazia.

**Execução paralela:** `Send` de `langgraph.types` despacha `contract_agent` e
`judicial_agent` em paralelo. O LangGraph aguarda os dois antes de avançar ao `report_agent`.

`run_analysis(query, filters={})` é a função pública — compila o grafo e chama `ainvoke`.

---

## 10. API — routes.py

| Método | Path | Status | Descrição |
|---|---|---|---|
| POST | `/api/v1/analyze` | 202 | Cria run, persiste pending no SQLite, dispara BackgroundTask |
| GET | `/api/v1/analyze/{run_id}` | 200/404 | Busca em memória primeiro, depois SQLite |
| GET | `/api/v1/analyses` | 200 | Lista histórico completo (para dashboard) |
| GET | `/api/v1/health` | 200 | Status + count de runs em memória |

`_runs: dict[str, RunStatus]` mantém os runs ativos em memória para polling rápido.
Após completar ou falhar, o run é persistido no SQLite via `upsert_run()`.

---

## 11. Persistência SQLite — app/db/database.py

Arquivo: `creditagent.db` na raiz do projeto (criado automaticamente no startup via lifespan).

Tabela `runs`:
```sql
run_id      TEXT PRIMARY KEY
query       TEXT
status      TEXT   -- pending | running | completed | failed
created_at  TEXT   -- ISO 8601
result_json TEXT   -- CreditAnalysis serializado como JSON (nullable)
error       TEXT   -- mensagem de erro (nullable)
```

Funções públicas:
- `init_db()` — cria a tabela se não existir (chamada no lifespan do FastAPI)
- `upsert_run(run)` — INSERT OR UPDATE; chamada em cada transição de status
- `fetch_run(run_id)` — busca um run pelo ID (fallback quando não está em memória)
- `fetch_all_runs(limit=100)` — lista todos os runs para o dashboard

O `result_json` armazena o `CreditAnalysis` serializado. Na leitura, é desserializado via
`CreditAnalysis.model_validate_json()`. Adicione `creditagent.db` ao `.gitignore`.

---

## 12. Regras de Comportamento

- Não adicionar dependências sem usar `poetry add`
- Não usar `print()` — sempre `structlog.get_logger()`
- Não criar endpoints síncronos — todos `async def`
- Não implementar autenticação, CORS ou middlewares não pedidos
- Não quebrar as assinaturas dos schemas (seção 7) nem as funções do DB (seção 11)
- Se algo não funcionar: reportar o erro exato antes de corrigir; mudanças de arquitetura
  requerem confirmação prévia

---

## 13. Verificação Final

```bash
make infra                  # sobe ChromaDB (porta 8001) + admin UI (porta 3001)
make generate-docs          # gera PDFs de teste
make ingest                 # indexa no ChromaDB
make dev                    # API em http://localhost:8000

# Testar fluxo completo
curl -s -X POST http://localhost:8000/api/v1/analyze \
  -H "Content-Type: application/json" \
  -d '{"query": "qual a taxa de juros em caso de inadimplência?"}' \
  | python -m json.tool

# Polling (substituir {run_id})
curl -s http://localhost:8000/api/v1/analyze/{run_id} | python -m json.tool

# Dashboard — histórico de análises
curl -s http://localhost:8000/api/v1/analyses | python -m json.tool

make test                   # 5 testes unitários devem passar
```

Admin ChromaDB UI: `http://localhost:3001` → Connection string: `http://chromadb:8000`
LangSmith: `smith.langchain.com` → projeto `credit-agent-demo`
