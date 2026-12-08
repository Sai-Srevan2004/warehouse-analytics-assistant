from datetime import date, datetime, time
from decimal import Decimal

from snowflake.connector import DictCursor
from snowflake.connector.errors import Error as SnowflakeError

from app.agents.sql_agent.state import SQLAgentState
from app.config.settings import MAX_ROWS
from app.database.connection import get_connection


def _to_python(value):
    """Plain JSON-friendly values so the LLM never sees Decimal(...) reprs."""
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    return value


def sql_execution_node(state: SQLAgentState) -> dict:
    if state["is_safe"] != "Yes":
        return {
            "sql_query_execution_result": {
                "success": False,
                "error": "SQL execution blocked because the query was not marked safe.",
            },
            "comments": "SQL execution blocked: query is not safe.",
        }

    sql_query = state["generated_sql_query"].strip()

    if not sql_query:
        return {
            "sql_query_execution_result": {
                "success": False,
                "error": "SQL query is empty.",
            },
            "comments": "SQL execution failed: empty query.",
        }

    try:
        with get_connection().cursor(DictCursor) as cur:
            cur.execute(sql_query)
            rows = cur.fetchmany(MAX_ROWS)
            columns = [col[0] for col in cur.description]
            query_id = cur.sfqid

        # The guard caps every query at MAX_ROWS, so a full page may be a cut-off.
        truncated = len(rows) >= MAX_ROWS

        result_data = {
            "success": True,
            "query_id": query_id,
            "columns": columns,
            "rows": [
                {key: _to_python(val) for key, val in row.items()} for row in rows
            ],
            "row_count": len(rows),
            "truncated": truncated,
        }

        return {
            "sql_query_execution_result": result_data,
            "comments": (
                f"SQL executed successfully. Result may be limited to {MAX_ROWS} rows."
                if truncated
                else "SQL executed successfully."
            ),
        }

    except SnowflakeError as error:
        return {
            "sql_query_execution_result": {"success": False, "error": str(error)},
            "comments": "SQL execution failed. Database error captured for correction.",
        }
