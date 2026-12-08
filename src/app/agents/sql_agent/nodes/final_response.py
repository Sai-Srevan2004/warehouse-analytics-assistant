from app.agents.sql_agent.conversation import update_conversation_history
from app.agents.sql_agent.state import SQLAgentState


def final_response_node(state: SQLAgentState) -> dict:
    """Single exit point: every path (success, clarification, failure) ends here."""
    if state["final_answer"].strip():
        answer = state["final_answer"]

    else:
        reason = state["comments"].strip() or "No further detail is available."
        answer = (
            f"I couldn't answer this after {state['retry_count']} correction "
            f"attempt(s).\nLast issue: {reason}"
        )
        if state["generated_sql_query"].strip():
            answer += (
                "\nLast SQL attempted (not a verified result):\n```sql\n"
                f"{state['generated_sql_query']}\n```"
            )
        answer += "\nPlease try rephrasing your question."

    return {
        "final_answer": answer,
        "messages": update_conversation_history(
            state["messages"], state["user_question"], answer
        ),
    }
