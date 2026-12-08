from app.agents.sql_agent.state import SQLAgentState
from app.utils.sql_validator import enforce_limit, validate_sql


def sql_validation_node(state: SQLAgentState) -> dict:
    generated_sql = state["generated_sql_query"]

    is_valid, validation_message = validate_sql(generated_sql)

    update = {
        "is_safe": "Yes" if is_valid else "No",
        "comments": validation_message,
    }

    if is_valid:
        # Written back to state so the SQL shown to the user is what ran.
        update["generated_sql_query"] = enforce_limit(generated_sql)

    return update
