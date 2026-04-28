import json

import structlog
from langchain_openai import ChatOpenAI
from langgraph.graph import END, StateGraph
from langgraph.types import Send

from app.agents.contract_agent import contract_agent_node
from app.agents.judicial_agent import judicial_agent_node
from app.agents.report_agent import report_agent_node
from app.agents.researcher import AgentState
from app.core.config import get_settings

logger = structlog.get_logger()

_ROUTING_PROMPT = (
    "Você é um roteador de análise de crédito estressado. "
    "Analise a query e decida quais especialistas devem ser consultados.\n\n"
    "Especialistas disponíveis:\n"
    "- \"contract\": contratos de cessão de crédito, garantias, cláusulas, juros, multas\n"
    "- \"judicial\": processos de execução, penhora, embargos, protestos, histórico judicial\n\n"
    "Query: {query}\n\n"
    "Responda APENAS com JSON válido, sem markdown: {{\"agents\": [\"contract\", \"judicial\"]}}\n"
    "Inclua apenas os especialistas relevantes. Se em dúvida, inclua ambos. "
    "Responda SEMPRE em português do Brasil."
)


def _parse_agents(content: str) -> list[str]:
    """Extrai lista de agentes do JSON retornado pelo LLM. Fallback: ambos os agentes."""
    try:
        parsed = json.loads(content)
        agents = parsed.get("agents", [])
        valid = [a for a in agents if a in ("contract", "judicial")]
        return valid or ["contract", "judicial"]
    except (json.JSONDecodeError, KeyError, AttributeError):
        return ["contract", "judicial"]


async def orchestrator_node(state: AgentState) -> dict:
    logger.info("orchestrator_routing_start", query=state["query"])
    settings = get_settings()
    llm = ChatOpenAI(
        model=settings.openai_chat_model,
        temperature=0,
        openai_api_key=settings.openai_api_key,
    )
    response = await llm.ainvoke([
        {"role": "user", "content": _ROUTING_PROMPT.format(query=state["query"])},
    ])
    agents = _parse_agents(response.content)
    logger.info("orchestrator_routing_done", agents_to_invoke=agents)
    return {"agents_to_invoke": agents}


def route_to_specialists(state: AgentState) -> list[Send]:
    agents = state.get("agents_to_invoke") or ["contract", "judicial"]
    sends = []
    if "contract" in agents:
        sends.append(Send("contract_agent", state))
    if "judicial" in agents:
        sends.append(Send("judicial_agent", state))
    return sends or [Send("contract_agent", state), Send("judicial_agent", state)]


def build_graph():
    graph = StateGraph(AgentState)

    graph.add_node("orchestrator", orchestrator_node)
    graph.add_node("contract_agent", contract_agent_node)
    graph.add_node("judicial_agent", judicial_agent_node)
    graph.add_node("report_agent", report_agent_node)

    graph.set_entry_point("orchestrator")
    graph.add_conditional_edges(
        "orchestrator",
        route_to_specialists,
        ["contract_agent", "judicial_agent"],
    )
    graph.add_edge("contract_agent", "report_agent")
    graph.add_edge("judicial_agent", "report_agent")
    graph.add_edge("report_agent", END)

    return graph.compile()


async def run_analysis(query: str, filters: dict = {}) -> dict:
    app = build_graph()
    initial_state = AgentState(
        query=query,
        agents_to_invoke=[],
        contract_chunks=[],
        contract_analysis="",
        judicial_chunks=[],
        judicial_analysis="",
        result={},
        error="",
    )
    final_state = await app.ainvoke(initial_state)
    return final_state.get("result", {})
