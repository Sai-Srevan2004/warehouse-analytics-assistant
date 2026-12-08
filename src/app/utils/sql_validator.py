import re

import sqlglot
from sqlglot import exp
from sqlglot.errors import OptimizeError, ParseError
from sqlglot.optimizer.qualify import qualify

from app.config.settings import MAX_ROWS, get_settings
from app.database.schema_inspector import get_database_schema

DIALECT = "snowflake"

FORBIDDEN_FUNCTIONS = {"get_ddl", "result_scan", "generator"}

_FENCE = re.compile(r"^```[a-zA-Z]*\s*\n?(.*?)\n?```\s*$", re.DOTALL)


def clean_sql(raw: str) -> str:
    """Strip whitespace and a surrounding Markdown fence from LLM output."""
    text = raw.strip()
    match = _FENCE.match(text)
    return match.group(1).strip() if match else text


def validate_sql(sql_query: str) -> tuple[bool, str]:
    """Return (is_valid, message). Message is fed back to the correction node."""
    if not sql_query or not sql_query.strip():
        return False, "SQL query is empty."

    try:
        statements = sqlglot.parse(sql_query, read=DIALECT)

        if len(statements) != 1 or statements[0] is None:
            return False, "Only one SQL statement is allowed."

        statement = statements[0]

        if not isinstance(statement, exp.Query):
            return False, "Only SELECT queries are allowed."

        if statement.find(exp.Into):
            return False, "SELECT INTO operations are not allowed."

        if statement.find(exp.Lock):
            return False, "Locking SELECT queries are not allowed."

        for function in statement.find_all(exp.Anonymous):
            name = function.name.lower()
            if name in FORBIDDEN_FUNCTIONS or name.startswith("system$"):
                return False, f"Prohibited SQL function: {function.name}"

        database_schema = get_database_schema()

        allowed_schema = {
            table_name: {
                column["name"]: str(column["type"]) for column in details["columns"]
            }
            for table_name, details in database_schema.items()
        }
        allowed_tables = {table.lower() for table in allowed_schema}

        cte_names = {cte.alias_or_name.lower() for cte in statement.find_all(exp.CTE)}

        settings = get_settings()
        database_name = settings.SNOWFLAKE_DATABASE.lower()
        schema_name = settings.SNOWFLAKE_SCHEMA.lower()

        for table in statement.find_all(exp.Table):
            table_name = table.name.lower()

            if table_name in cte_names:
                continue

            if table_name not in allowed_tables:
                return False, f"Unknown table: {table.name or table.sql()}"

            if table.db and table.db.lower() != schema_name:
                return False, f"Access to schema '{table.db}' is not allowed."

            if table.catalog and table.catalog.lower() != database_name:
                return False, f"Access to database '{table.catalog}' is not allowed."

        qualify(
            statement.copy(),
            dialect=DIALECT,
            schema=allowed_schema,
            validate_qualify_columns=True,
        )

        return True, "SQL passed safety validation."

    except ParseError:
        return False, "SQL syntax parsing failed."

    except OptimizeError as error:
        return False, f"Schema validation failed: {error}"

    except Exception as error:
        return False, f"SQL validation failed: {error}"


def enforce_limit(sql_query: str, max_rows: int = MAX_ROWS) -> str:
    """Cap the outer query at max_rows. Call only after validate_sql passes."""
    statement = sqlglot.parse_one(sql_query, read=DIALECT)

    limit = statement.args.get("limit")
    if limit is not None:
        try:
            if int(limit.expression.name) <= max_rows:
                return statement.sql(dialect=DIALECT)
        except (ValueError, AttributeError):
            pass

    return statement.limit(max_rows).sql(dialect=DIALECT)
