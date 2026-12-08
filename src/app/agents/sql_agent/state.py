from typing import Any, TypedDict


class SQLAgentState(TypedDict):
    messages: list[Any]
    user_question: str
    curated_ques: str
    prompt_query_context: str
    generated_sql_query: str
    is_safe: str
    # Latest status/reason written by a node. The validator's rejection reason
    # lives here and is read by the correction node and the final response.
    comments: str
    sql_query_execution_result: Any
    final_answer: str
    retry_count: int
