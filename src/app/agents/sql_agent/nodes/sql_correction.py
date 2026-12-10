
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate

from app.agents.sql_agent.state import SQLAgentState
from app.config.settings import MAX_RETRIES
from app.database.schema_inspector import get_schema_context
from app.prompts.sql_correction import SQL_CORRECTION_PROMPT
from app.utils.llm import get_llm
from app.utils.sql_validator import clean_sql


def sql_correction_node(state: SQLAgentState) -> dict:
    execution_result = state.get("sql_query_execution_result") or {}

    if execution_result.get("success"):
        return {
            "comments": "SQL execution succeeded. Correction is not required."
        }

    error = (
        execution_result.get("error")
        or state.get("comments")
        or "Unknown SQL validation or execution error."
    )

    retry_count = state.get("retry_count", 0)

    if retry_count >= MAX_RETRIES:
        return {
            "comments": (
                f"SQL correction stopped. Maximum of {MAX_RETRIES} "
                f"correction attempts reached. Last error: {error}"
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
            "retry_count": retry_count + 1,
            "generated_sql_query": "",
            "comments": (
                f"SQL correction failed: LLM returned an empty query. "
                f"Last error: {error}"
            ),
        }

    if corrected_sql.strip().rstrip(";") == (
        state["generated_sql_query"].strip().rstrip(";")
    ):
        return {
            "retry_count": retry_count + 1,
            "generated_sql_query": "",
            "comments": (
                "SQL correction failed: LLM returned the same SQL query "
                f"without fixing the error. Last error: {error}"
            ),
        }

    return {
        "generated_sql_query": corrected_sql,
        "retry_count": retry_count + 1,
        "is_safe": "No",
        "sql_query_execution_result": {},
        "comments": f"SQL corrected after error: {error}",
    }
