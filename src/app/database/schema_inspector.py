
from functools import lru_cache
from pathlib import Path

from snowflake.connector import DictCursor

from app.config.settings import get_settings
from app.database.connection import get_connection


SCHEMA_NOTES_PATH = (
    Path(__file__).resolve().parents[1]
    / "config"
    / "schema_notes.md"
)


def _quote_identifier(identifier: str) -> str:
    """Safely quote a Snowflake identifier."""
    escaped = identifier.replace('"', '""')
    return f'"{escaped}"'


def _show(cur, statement: str) -> list[dict]:
    """Execute a SHOW statement and return dictionary rows."""
    try:
        cur.execute(statement)
        return cur.fetchall()
    except Exception:
        # Metadata visibility depends on the Snowflake role.
        return []


@lru_cache(maxsize=1)
def get_database_schema() -> dict:
    """
    Discover tables, columns, primary keys and foreign keys
    from the configured Snowflake database and schema.
    """
    settings = get_settings()

    database = settings.SNOWFLAKE_DATABASE
    schema = settings.SNOWFLAKE_SCHEMA

    quoted_database = _quote_identifier(database)
    quoted_schema = _quote_identifier(schema)

    qualified_schema = f"{quoted_database}.{quoted_schema}"

    information_schema_columns = (
        f"{quoted_database}.INFORMATION_SCHEMA.COLUMNS"
    )

    query = f"""
        SELECT
            TABLE_NAME,
            COLUMN_NAME,
            DATA_TYPE,
            IS_NULLABLE,
            COLUMN_DEFAULT,
            COMMENT
        FROM {information_schema_columns}
        WHERE TABLE_SCHEMA = %s
        ORDER BY TABLE_NAME, ORDINAL_POSITION
    """

    connection = get_connection()

    with connection.cursor(DictCursor) as cur:
        cur.execute(query, (schema,))
        column_rows = cur.fetchall()

        primary_key_rows = _show(
            cur,
            f"SHOW PRIMARY KEYS IN SCHEMA {qualified_schema}",
        )

        foreign_key_rows = _show(
            cur,
            f"SHOW IMPORTED KEYS IN SCHEMA {qualified_schema}",
        )

    tables = {}

    for row in column_rows:
        table_name = row["TABLE_NAME"]

        if table_name not in tables:
            tables[table_name] = {
                "columns": {},
                "primary_keys": [],
                "foreign_keys": [],
            }

        tables[table_name]["columns"][row["COLUMN_NAME"]] = {
            "data_type": row["DATA_TYPE"],
            "nullable": row["IS_NULLABLE"] == "YES",
            "default": row["COLUMN_DEFAULT"],
            "comment": row["COMMENT"],
        }

    # Collect primary keys.
    for row in primary_key_rows:
        table_name = row["table_name"]
        column_name = row["column_name"]

        if table_name in tables:
            tables[table_name]["primary_keys"].append(column_name)

    # Collect imported foreign keys.
    for row in foreign_key_rows:
        table_name = row["fk_table_name"]
        column_name = row["fk_column_name"]

        if table_name not in tables:
            continue

        tables[table_name]["foreign_keys"].append(
            {
                "column": column_name,
                "referenced_table": row["pk_table_name"],
                "referenced_column": row["pk_column_name"],
                "constraint_name": row["fk_name"],
            }
        )

    return {
        "database": database,
        "schema": schema,
        "tables": tables,
    }


def refresh_schema() -> None:
    """Clear cached schema metadata."""
    get_database_schema.cache_clear()


def format_schema_for_prompt(schema_info: dict | None = None) -> str:
    """Format discovered schema metadata for an LLM prompt."""
    schema_info = schema_info or get_database_schema()

    lines = [
        f"Database: {schema_info['database']}",
        f"Schema: {schema_info['schema']}",
        "",
    ]

    for table_name, table_info in schema_info["tables"].items():
        lines.append(f"TABLE: {table_name}")
        lines.append("COLUMNS:")

        for column_name, column_info in table_info["columns"].items():
            nullable = (
                "NULLABLE" if column_info["nullable"] else "NOT NULL"
            )

            lines.append(
                f"  - {column_name} "
                f"({column_info['data_type']}, {nullable})"
            )

            if column_info["comment"]:
                lines.append(f"    Comment: {column_info['comment']}")

        if table_info["primary_keys"]:
            lines.append(
                f"PRIMARY KEY: {', '.join(table_info['primary_keys'])}"
            )

        if table_info["foreign_keys"]:
            lines.append("FOREIGN KEYS:")

            for fk in table_info["foreign_keys"]:
                lines.append(
                    f"  - {fk['column']} -> "
                    f"{fk['referenced_table']}."
                    f"{fk['referenced_column']}"
                )

        lines.append("")

    return "\n".join(lines)


def get_schema_context() -> str:
    """Combine discovered metadata with optional business notes."""
    schema_context = format_schema_for_prompt()

    if SCHEMA_NOTES_PATH.exists():
        notes = SCHEMA_NOTES_PATH.read_text(encoding="utf-8").strip()

        if notes:
            schema_context += (
                "\n\nBUSINESS RULES AND JOIN NOTES:\n"
                f"{notes}"
            )

    return schema_context
