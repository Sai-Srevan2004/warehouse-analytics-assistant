from uuid import uuid4

from app.database.connection import dispose_connection, test_database_connection
from app.utils.sql_agent_runner import run_sql_agent


def main():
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
    main()
