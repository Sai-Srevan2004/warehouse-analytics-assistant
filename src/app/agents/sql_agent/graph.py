from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from app.agents.sql_agent.nodes.clarification import clarification_node
from app.agents.sql_agent.nodes.final_response import final_response_node
from app.agents.sql_agent.nodes.query_curation import query_curation_node
from app.agents.sql_agent.nodes.result_interpretation import result_interpretation_node
from app.agents.sql_agent.nodes.sql_correction import sql_correction_node
from app.agents.sql_agent.nodes.sql_execution import sql_execution_node
from app.agents.sql_agent.nodes.sql_generation import sql_generation_node
from app.agents.sql_agent.nodes.sql_validation import sql_validation_node
from app.agents.sql_agent.routers import (
    route_after_correction,
    route_after_execution,
    route_after_query_curation,
    route_after_validation,
)
from app.agents.sql_agent.state import SQLAgentState


def build_sql_agent(checkpointer=None):
    """Build the graph. Pass checkpointer=None when embedding as a subgraph."""
    graph = StateGraph(SQLAgentState)

    graph.add_node("query_curation", query_curation_node)
    graph.add_node("sql_generation", sql_generation_node)
    graph.add_node("sql_validation", sql_validation_node)
    graph.add_node("sql_execution", sql_execution_node)
    graph.add_node("sql_correction", sql_correction_node)
    graph.add_node("result_interpretation", result_interpretation_node)
    graph.add_node("clarification", clarification_node)
    graph.add_node("final_response", final_response_node)

    graph.add_edge(START, "query_curation")

    graph.add_conditional_edges(
        "query_curation",
        route_after_query_curation,
        {"clarification": "clarification", "sql_generation": "sql_generation"},
    )

    graph.add_edge("sql_generation", "sql_validation")

    graph.add_conditional_edges(
        "sql_validation",
        route_after_validation,
        {
            "sql_execution": "sql_execution",
            "sql_correction": "sql_correction",
            "final_response": "final_response",
        },
    )

    graph.add_conditional_edges(
        "sql_execution",
        route_after_execution,
        {
            "result_interpretation": "result_interpretation",
            "sql_correction": "sql_correction",
            "final_response": "final_response",
        },
    )

    # Corrected SQL is always validated again before it can run.
    graph.add_conditional_edges(
        "sql_correction",
        route_after_correction,
        {"sql_validation": "sql_validation", "final_response": "final_response"},
    )

    # Every terminal path goes through final_response so history is always saved.
    graph.add_edge("result_interpretation", "final_response")
    graph.add_edge("clarification", "final_response")
    graph.add_edge("final_response", END)

    return graph.compile(checkpointer=checkpointer)


sql_agent = build_sql_agent(MemorySaver())
