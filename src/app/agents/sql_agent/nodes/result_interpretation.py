import json

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate

from app.agents.sql_agent.state import SQLAgentState
from app.config.settings import PROMPT_ROW_LIMIT
from app.prompts.result_interpretation import RESULT_INTERPRETATION_PROMPT
from app.utils.llm import get_llm


def _evidence_block(sql_query: str, result: dict) -> str:
    """Citation appended by code, never written by the LLM."""
    lines = ["", "---", "Evidence", "SQL used:", "```sql", sql_query, "```"]
    if result.get("query_id"):
        lines.append(f"Snowflake query ID: {result['query_id']}")
    lines.append(f"Rows returned: {result.get('row_count', 0)}")
    return "\n".join(lines)


def result_interpretation_node(state: SQLAgentState) -> dict:
    result = state["sql_query_execution_result"]

    # Only the first rows go to the LLM; counts and flags stay accurate.
    payload = {
        "columns": result["columns"],
        "rows": result["rows"][:PROMPT_ROW_LIMIT],
        "row_count": result["row_count"],
        "shown_rows": min(result["row_count"], PROMPT_ROW_LIMIT),
        "truncated": result["truncated"],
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
        "final_answer": answer.strip()
        + "\n"
        + _evidence_block(state["generated_sql_query"], result)
    }
