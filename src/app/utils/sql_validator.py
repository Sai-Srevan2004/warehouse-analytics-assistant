
import re

import sqlglot
from sqlglot import exp
from sqlglot.errors import OptimizeError, ParseError
from sqlglot.optimizer.qualify import qualify

from app.config.settings import MAX_ROWS, get_settings
from app.database.schema_inspector import get_database_schema


DIALECT = "snowflake"

FORBIDDEN_FUNCTIONS = {
    "get_ddl",
    "result_scan",
    "generator",
    "identifier",
}

FORBIDDEN_NODES = {
    "Insert",
    "Update",
    "Delete",
    "Merge",
    "Create",
    "Drop",
    "Alter",
    "TruncateTable",
    "Copy",
    "Put",
    "Remove",
    "Grant",
    "Revoke",
    "Command",
    "Transaction",
    "Commit",
    "Rollback",
    "Use",
    "Set",
    "Unset",
    "Call",
    "Execute",
}

ALLOWED_QUERY_TYPES = (
    exp.Select,
    exp.Union,
    exp.Intersect,
    exp.Except,
)

_FENCE = re.compile(
    r"^```[a-zA-Z]*\s*\n?(.*?)\n?```\s*$",
    re.DOTALL,
)


def clean_sql(raw: str) -> str:
    """Strip whitespace and surrounding Markdown fences."""
    text = raw.strip()
    match = _FENCE.match(text)
    return match.group(1).strip() if match else text


def _get_blocked_columns() -> set[str]:
    """Read and normalize blocked column names from settings."""
    configured_columns = get_settings().BLOCKED_COLUMNS

    return {
        column.strip().strip('"').lower()
        for column in configured_columns.split(",")
        if column.strip()
    }


def _build_allowed_schema(schema_info: dict) -> dict:
    """Convert discovered metadata into SQLGlot's schema format."""
    allowed_schema = {}

    for table_name, table_info in schema_info.get("tables", {}).items():
        allowed_schema[table_name.lower()] = {
            column_name.lower(): str(column_info["data_type"])
            for column_name, column_info in table_info.get(
                "columns", {}
            ).items()
        }

    return allowed_schema


def _validate_query_structure(
    statement: exp.Expression,
) -> tuple[bool, str]:
    """Reject non-read-only operations and prohibited SQL constructs."""

    if not isinstance(statement, ALLOWED_QUERY_TYPES):
        return False, "Only SELECT queries are allowed."

    for node in statement.walk():
        if node.__class__.__name__ in FORBIDDEN_NODES:
            return (
                False,
                f"Prohibited SQL operation: {node.__class__.__name__}",
            )

    if statement.find(exp.Into):
        return False, "SELECT INTO operations are not allowed."

    if statement.find(exp.Lock):
        return False, "Locking SELECT queries are not allowed."

    return True, "Query structure is allowed."


def _validate_functions(
    statement: exp.Expression,
) -> tuple[bool, str]:
    """Reject known prohibited SQL functions."""

    for function in statement.find_all(exp.Func):
        if isinstance(function, exp.Anonymous):
            function_name = function.name
        else:
            function_name = function.sql_name()

        normalized_name = function_name.lower()

        if (
            normalized_name in FORBIDDEN_FUNCTIONS
            or normalized_name.startswith("system$")
        ):
            return False, f"Prohibited SQL function: {function_name}"

    return True, "SQL functions are allowed."


def _validate_table_references(
    statement: exp.Expression,
    schema_info: dict,
    allowed_tables: set[str],
    database_name: str,
    schema_name: str,
) -> tuple[bool, str, list[str]]:
    """
    Ensure physical table references stay in the configured schema.

    Returns the validated physical table names for wildcard checks.
    """
    cte_names = {
        cte.alias_or_name.lower()
        for cte in statement.find_all(exp.CTE)
    }

    referenced_tables = []

    for table in statement.find_all(exp.Table):
        table_name = table.name.lower()

        # A CTE is a logical query result, not a physical table.
        if table_name in cte_names:
            continue

        if table_name not in allowed_tables:
            return (
                False,
                f"Unknown or inaccessible table: {table.name}",
                [],
            )

        # SQLGlot: table.db = schema, table.catalog = database.
        if table.db and table.db.lower() != schema_name.lower():
            return (
                False,
                f"Access to schema '{table.db}' is not allowed.",
                [],
            )

        if table.catalog and table.catalog.lower() != database_name.lower():
            return (
                False,
                f"Access to database '{table.catalog}' is not allowed.",
                [],
            )

        referenced_tables.append(table_name)

    return True, "Table references are valid.", referenced_tables


def _validate_blocked_columns(
    statement: exp.Expression,
    blocked_columns: set[str],
    schema_info: dict,
    referenced_tables: list[str],
) -> tuple[bool, str]:
    """Reject restricted columns and unsafe wildcard projections."""

    if not blocked_columns:
        return True, "No blocked columns configured."

    # Explicit references to restricted columns.
    for column in statement.find_all(exp.Column):
        column_name = column.name.strip('"').lower()

        if column_name in blocked_columns:
            return (
                False,
                f"Access to restricted column '{column.name}' is not allowed.",
            )

    # SELECT * and table.* can expose restricted columns.
    has_wildcard = any(
        column.name == "*"
        for column in statement.find_all(exp.Column)
    ) or any(
        True for _ in statement.find_all(exp.Star)
    )

    if has_wildcard:
        tables = schema_info.get("tables", {})

        for table_name in referenced_tables:
            table_info = next(
                (
                    info
                    for name, info in tables.items()
                    if name.lower() == table_name
                ),
                None,
            )

            if not table_info:
                continue

            table_columns = {
                name.lower()
                for name in table_info.get("columns", {})
            }

            restricted = table_columns.intersection(blocked_columns)

            if restricted:
                return (
                    False,
                    "Wildcard selection is not allowed because "
                    f"table '{table_name}' contains restricted columns.",
                )

    return True, "No restricted columns referenced."


def validate_sql(sql_query: str) -> tuple[bool, str]:
    """
    Validate a single analytical query against the configured
    Snowflake schema and column restrictions.
    """
    if not sql_query or not sql_query.strip():
        return False, "SQL query is empty."

    try:
        statements = sqlglot.parse(sql_query, read=DIALECT)

        if len(statements) != 1 or statements[0] is None:
            return False, "Only one SQL statement is allowed."

        statement = statements[0]

        # 1. Validate the query structure.
        structure_valid, structure_message = _validate_query_structure(
            statement
        )

        if not structure_valid:
            return False, structure_message

        # 2. Validate functions.
        functions_valid, function_message = _validate_functions(statement)

        if not functions_valid:
            return False, function_message

        # 3. Load dynamically discovered schema.
        schema_info = get_database_schema()
        allowed_schema = _build_allowed_schema(schema_info)
        allowed_tables = set(allowed_schema)

        settings = get_settings()

        # 4. Validate physical table references.
        tables_valid, table_message, referenced_tables = (
            _validate_table_references(
                statement=statement,
                schema_info=schema_info,
                allowed_tables=allowed_tables,
                database_name=settings.SNOWFLAKE_DATABASE,
                schema_name=settings.SNOWFLAKE_SCHEMA,
            )
        )

        if not tables_valid:
            return False, table_message

        # 5. Resolve columns and aliases against discovered metadata.
        qualified_statement = qualify(
            statement.copy(),
            dialect=DIALECT,
            schema=allowed_schema,
            validate_qualify_columns=True,
        )

        # 6. Check restricted columns after qualification.
        columns_valid, column_message = _validate_blocked_columns(
            statement=qualified_statement,
            blocked_columns=_get_blocked_columns(),
            schema_info=schema_info,
            referenced_tables=referenced_tables,
        )

        if not columns_valid:
            return False, column_message

        return True, "SQL passed safety validation."

    except ParseError:
        return False, "SQL syntax parsing failed."

    except OptimizeError as error:
        return False, f"Schema or column validation failed: {error}"

    except Exception as error:
        return False, f"SQL validation failed: {error}"


def enforce_limit(
    sql_query: str,
    max_rows: int = MAX_ROWS,
) -> str:
    """
    Apply an outer row limit without changing the original query's
    filtering, ordering, or inner LIMIT semantics.
    """
    if max_rows <= 0:
        raise ValueError("max_rows must be greater than zero.")

    statements = sqlglot.parse(sql_query, read=DIALECT)

    if len(statements) != 1 or statements[0] is None:
        raise ValueError("Only one SQL statement is allowed.")

    statement = statements[0]

    if not isinstance(statement, ALLOWED_QUERY_TYPES):
        raise ValueError("Only SELECT queries can be limited.")

    # The input is parsed as an AST and the limit is an integer,
    # so this does not interpolate user-controlled SQL.
    wrapped_query = (
        f"SELECT * FROM ({statement.sql(dialect=DIALECT)}) "
        f"AS _guarded_query LIMIT {int(max_rows)}"
    )

    return sqlglot.parse_one(
        wrapped_query,
        read=DIALECT,
    ).sql(dialect=DIALECT)
