
from datetime import date, datetime, time
from decimal import Decimal

from snowflake.connector import DictCursor
from snowflake.connector.errors import Error as SnowflakeError

from app.config.settings import MAX_ROWS, get_settings
from app.database.connection import get_connection
from app.utils.sql_validator import enforce_limit, validate_sql


def _to_python(value):
    """Convert Snowflake values into JSON-friendly Python values."""
    if isinstance(value, Decimal):
        # Preserve numeric precision instead of converting to float.
        return (
            int(value)
            if value == value.to_integral_value()
            else str(value)
        )

    if isinstance(value, (datetime, date, time)):
        return value.isoformat()

    if isinstance(value, dict):
        return {
            key: _to_python(item)
            for key, item in value.items()
        }

    if isinstance(value, (list, tuple)):
        return [_to_python(item) for item in value]

    return value


def run_query(sql_query: str) -> dict:
    """
    Validate and execute a read-only analytical query in Snowflake.

    This is the shared execution entry point for all agents.
    """
    if not sql_query or not sql_query.strip():
        return {
            "success": False,
            "error": "SQL query is empty.",
            "error_stage": "validation",
        }

    settings = get_settings()

    # 1. Validate SQL against the discovered Snowflake schema.
    try:
        is_valid, validation_message = validate_sql(sql_query)

        if not is_valid:
            return {
                "success": False,
                "error": validation_message,
                "error_stage": "validation",
            }

        # Fetch one extra row to detect whether the result exceeds MAX_ROWS.
        safe_sql = enforce_limit(sql_query, MAX_ROWS + 1)

    except Exception as error:
        return {
            "success": False,
            "error": str(error),
            "error_stage": "validation",
        }

    # 2. Execute the validated query with a server-side timeout.
    try:
        with get_connection().cursor(DictCursor) as cur:
            cur.execute(
                safe_sql,
                timeout=settings.SNOWFLAKE_STATEMENT_TIMEOUT,
            )

            fetched_rows = cur.fetchmany(MAX_ROWS + 1)

            columns = (
                [column[0] for column in cur.description]
                if cur.description
                else []
            )

            query_id = cur.sfqid

        # Keep at most MAX_ROWS rows for downstream processing.
        truncated = len(fetched_rows) > MAX_ROWS
        rows = fetched_rows[:MAX_ROWS]

        converted_rows = [
            {
                key: _to_python(value)
                for key, value in row.items()
            }
            for row in rows
        ]

        return {
            "success": True,
            "query_id": query_id,
            "columns": columns,
            "rows": converted_rows,
            "row_count": len(converted_rows),
            "truncated": truncated,
        }

    except SnowflakeError as error:
        return {
            "success": False,
            "error": str(error),
            "error_stage": "execution",
        }

    except Exception as error:
        return {
            "success": False,
            "error": str(error),
            "error_stage": "execution",
        }
