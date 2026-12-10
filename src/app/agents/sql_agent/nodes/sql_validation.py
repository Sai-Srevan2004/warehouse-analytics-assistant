
from app.agents.sql_agent.state import SQLAgentState
from app.utils.sql_validator import enforce_limit, validate_sql


def sql_validation_node(state: SQLAgentState) -> dict:
    generated_sql = state.get("generated_sql_query", "").strip()

    if not generated_sql:
        return {
            "is_safe": "No",
            "comments": "SQL validation failed: generated SQL is empty.",
        }

    is_valid, validation_message = validate_sql(generated_sql)

    if not is_valid:
        return {
            "is_safe": "No",
            "comments": validation_message,
        }

    try:
        limited_sql = enforce_limit(generated_sql)
    except Exception as error:
        return {
            "is_safe": "No",
            "comments": f"SQL row-limit enforcement failed: {error}",
        }

    return {
        "is_safe": "Yes",
        "generated_sql_query": limited_sql,
        "comments": "SQL passed validation and row-limit enforcement.",
    }
