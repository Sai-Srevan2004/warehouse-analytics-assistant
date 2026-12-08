from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate

from app.agents.sql_agent.state import SQLAgentState
from app.config.settings import MAX_RETRIES
from app.database.schema_inspector import get_schema_context
from app.prompts.sql_correction import SQL_CORRECTION_PROMPT
from app.utils.llm import get_llm
from app.utils.sql_validator import clean_sql


def sql_correction_node(state: SQLAgentState) -> dict:
    execution_result = state["sql_query_execution_result"] or {}

    if execution_result.get("success"):
        return {"comments": "SQL execution succeeded. Correction is not required."}

    # After an execution failure the error is in the result; after a validation
    # rejection the reason is in comments.
    error = execution_result.get("error") or state["comments"] or "Unknown error"

    if state["retry_count"] >= MAX_RETRIES:
        return {
            "comments": (
                f"SQL correction stopped. Maximum of {MAX_RETRIES} correction "
                f"attempts reached. Last error: {error}"
            )
        }

    chain = (
        ChatPromptTemplate.from_template(SQL_CORRECTION_PROMPT)
        | get_llm()
        | StrOutputParser()
    )

    corrected_sql = clean_sql(
        chain.invoke(
            {
                "schema": get_schema_context(),
                "question": state["curated_ques"],
                "context": state["prompt_query_context"],
                "failed_sql": state["generated_sql_query"],
                "error": error,
            }
        )
    )

    if not corrected_sql:
        return {
            "retry_count": state["retry_count"] + 1,
            "comments": f"SQL correction failed: LLM returned an empty query. Last error: {error}",
        }

    return {
        "generated_sql_query": corrected_sql,
        "retry_count": state["retry_count"] + 1,
        "is_safe": "No",
        "sql_query_execution_result": {},
        "comments": f"SQL corrected after error: {error}",
    }
