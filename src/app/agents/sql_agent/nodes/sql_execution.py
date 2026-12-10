
from app.agents.sql_agent.state import SQLAgentState
from app.database.query_runner import run_query


def sql_execution_node(state: SQLAgentState) -> dict:
    """Execute SQL through the shared Snowflake query runner."""

    if state["is_safe"] != "Yes":
        return {
            "sql_query_execution_result": {
                "success": False,
                "error": (
                    "SQL execution blocked because the query "
                    "was not marked safe."
                ),
                "error_stage": "validation",
            },
            "comments": "SQL execution blocked: query is not safe.",
        }

    sql_query = state.get("generated_sql_query", "").strip()

    if not sql_query:
        return {
            "sql_query_execution_result": {
                "success": False,
                "error": "SQL query is empty.",
                "error_stage": "validation",
            },
            "comments": "SQL execution failed: empty query.",
        }

    result = run_query(sql_query)

    if result["success"]:
        truncated = result["truncated"]

        comments = (
            f"SQL executed successfully. Results were capped at "
            f"{result['row_count']} rows."
            if truncated
            else "SQL executed successfully."
        )
    else:
        comments = (
            "SQL validation failed. Reason captured for correction."
            if result.get("error_stage") == "validation"
            else "SQL execution failed. Database error captured for correction."
        )
    

    return {
        "sql_query_execution_result": result,
        "comments": comments,
    }
