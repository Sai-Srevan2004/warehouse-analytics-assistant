from app.config.settings import MAX_RETRIES


def route_after_query_curation(state):
    if state["comments"].startswith("CLARIFICATION_REQUIRED"):
        return "clarification"

    return "sql_generation"


def route_after_validation(state):
    if state["is_safe"] == "Yes":
        return "sql_execution"

    if state["retry_count"] < MAX_RETRIES:
        return "sql_correction"

    return "final_response"


def route_after_execution(state):
    execution_result = state["sql_query_execution_result"]

    if execution_result.get("success"):
        return "result_interpretation"

    if state["retry_count"] < MAX_RETRIES:
        return "sql_correction"

    return "final_response"


def route_after_correction(state):
    if state["generated_sql_query"].strip():
        return "sql_validation"

    return "final_response"
