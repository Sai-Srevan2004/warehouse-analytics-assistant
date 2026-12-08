from app.agents.sql_agent.graph import sql_agent
from app.agents.sql_agent.state import SQLAgentState


def run_sql_agent(user_question: str, thread_id: str) -> dict:
    config = {"configurable": {"thread_id": thread_id}}

    previous_state = sql_agent.get_state(config)
    previous_messages = previous_state.values.get("messages", [])

    # Everything except the conversation history is reset each turn, so
    # retry_count, is_safe and final_answer never leak from the previous question.
    initial_state: SQLAgentState = {
        "messages": previous_messages,
        "user_question": user_question,
        "curated_ques": "",
        "prompt_query_context": "",
        "generated_sql_query": "",
        "is_safe": "No",
        "comments": "",
        "sql_query_execution_result": {},
        "final_answer": "",
        "retry_count": 0,
    }

    return sql_agent.invoke(initial_state, config=config)
