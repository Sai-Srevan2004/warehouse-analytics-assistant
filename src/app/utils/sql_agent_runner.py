from uuid import uuid4

from app.agents.sql_agent.graph import sql_agent
from app.agents.sql_agent.state import SQLAgentState
from app.database.connection import dispose_connection, test_database_connection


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


def chat() -> None:
    """Interactive terminal chat with the SQL agent only."""
    thread_id = str(uuid4())

    print("\n" + "=" * 55)
    print("           WAREHOUSE ANALYTICS - SQL AGENT")
    print("=" * 55)

    if not test_database_connection():
        print("Cannot connect to Snowflake. Check your .env and role grants.")
        return

    print("Connected to Snowflake (GOLD, read-only).")
    print("Ask questions about the warehouse. Type 'exit' or 'quit' to stop.")
    print("-" * 55)

    try:
        while True:
            try:
                user_question = input("\nYou: ").strip()

                if not user_question:
                    continue

                if user_question.lower() in {"exit", "quit"}:
                    print("\nGoodbye!")
                    break

                result = run_sql_agent(user_question=user_question, thread_id=thread_id)

                print("\nAssistant:")
                print(result["final_answer"])

            except KeyboardInterrupt:
                print("\n\nGoodbye!")
                break

            except Exception as error:
                print(f"\nError: {error}")
    finally:
        dispose_connection()


if __name__ == "__main__":
    chat()