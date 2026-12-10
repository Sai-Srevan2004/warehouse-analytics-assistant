
import json

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate

from app.agents.sql_agent.state import SQLAgentState
from app.config.settings import MAX_ROWS, PROMPT_ROW_LIMIT
from app.prompts.result_interpretation import RESULT_INTERPRETATION_PROMPT
from app.utils.llm import get_llm


def _evidence_block(sql_query: str, result: dict) -> str:
    """Append execution evidence using code, not LLM-generated content."""
    lines = [
        "",
        "---",
        "Evidence",
        "SQL used:",
        "```sql",
        sql_query,
        "```",
    ]

    query_id = result.get("query_id")
    if query_id:
        lines.append(f"Snowflake query ID: {query_id}")

    rows_fetched = result.get("row_count", 0)
    lines.append(f"Rows fetched: {rows_fetched}")

    if result.get("truncated"):
        lines.append(
            f"Result reached the configured {MAX_ROWS}-row retrieval cap. "
            "Additional matching rows may exist."
        )

    return "\n".join(lines)


def result_interpretation_node(state: SQLAgentState) -> dict:
    result = state.get("sql_query_execution_result") or {}

    if not result.get("success"):
        error = result.get("error", "Unknown SQL execution error.")
        return {
            "final_answer": f"I couldn't interpret the query results because execution failed: {error}"
        }

    rows = result.get("rows") or []
    columns = result.get("columns") or []
    row_count = result.get("row_count", len(rows))
    truncated = result.get("truncated", False)

    # Bound the data sent to the LLM.
    visible_rows = rows[:PROMPT_ROW_LIMIT]

    payload = {
        "columns": columns,
        "rows": visible_rows,
        "row_count": row_count,
        "shown_rows": len(visible_rows),
        "truncated": truncated,
    }

    chain = (
        ChatPromptTemplate.from_template(RESULT_INTERPRETATION_PROMPT)
        | get_llm()
        | StrOutputParser()
    )

    answer = chain.invoke(
        {
            "question": state["user_question"],
            "sql_query": state["generated_sql_query"],
            "execution_result": json.dumps(payload, default=str),
        }
    )

    return {
        "final_answer": (
            answer.strip()
            + "\n"
            + _evidence_block(state["generated_sql_query"], result)
        )
    }
