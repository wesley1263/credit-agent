from langgraph.graph import END, StateGraph

from app.agents.analyzer import analyzer_node
from app.agents.researcher import AgentState, researcher_node
from app.agents.reviewer import reviewer_node


def build_graph():
    graph = StateGraph(AgentState)
    graph.add_node("researcher", researcher_node)
    graph.add_node("analyzer", analyzer_node)
    graph.add_node("reviewer", reviewer_node)
    graph.set_entry_point("researcher")
    graph.add_edge("researcher", "analyzer")
    graph.add_edge("analyzer", "reviewer")
    graph.add_edge("reviewer", END)
    return graph.compile()


async def run_analysis(query: str, filters: dict = {}) -> dict:
    app = build_graph()
    initial_state = AgentState(
        query=query,
        chunks=[],
        analysis="",
        result={},
        error="",
    )
    final_state = await app.ainvoke(initial_state)
    return final_state.get("result", {})
