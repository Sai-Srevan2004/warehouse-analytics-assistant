from functools import lru_cache
from pathlib import Path

from snowflake.connector import DictCursor

from app.config.settings import get_settings
from app.database.connection import get_connection

SCHEMA_NOTES_PATH = Path(__file__).resolve().parents[1] / "config" / "schema_notes.md"


def _show(cur, statement: str) -> list[dict]:
    """Run a SHOW command; return [] if the role cannot see constraints."""
    try:
        cur.execute(statement)
        return cur.fetchall()
    except Exception:
        return []


@lru_cache(maxsize=1)
def get_database_schema() -> dict:
    """
    Inspect the GOLD schema only.

    Returns table names, columns (with comments), primary keys and foreign
    keys. Does not retrieve table records. Cached for the process lifetime;
    call refresh_schema() after a DDL change.
    """
    s = get_settings()
    schema_name = s.SNOWFLAKE_SCHEMA.upper()
    qualified = f"{s.SNOWFLAKE_DATABASE}.{schema_name}"

    schema: dict = {}

    with get_connection().cursor(DictCursor) as cur:
        cur.execute(
            """
            SELECT TABLE_NAME, COLUMN_NAME, DATA_TYPE, IS_NULLABLE,
                   COLUMN_DEFAULT, COMMENT
            FROM INFORMATION_SCHEMA.COLUMNS
            WHERE TABLE_SCHEMA = %s
            ORDER BY TABLE_NAME, ORDINAL_POSITION
            """,
            (schema_name,),
        )
        for row in cur.fetchall():
            table = schema.setdefault(
                row["TABLE_NAME"],
                {"columns": [], "primary_key": [], "foreign_keys": []},
            )
            table["columns"].append(
                {
                    "name": row["COLUMN_NAME"],
                    "type": row["DATA_TYPE"],
                    "nullable": row["IS_NULLABLE"] == "YES",
                    "default": row["COLUMN_DEFAULT"],
                    "comment": row["COMMENT"],
                }
            )

        for row in _show(cur, f"SHOW PRIMARY KEYS IN SCHEMA {qualified}"):
            if row["table_name"] in schema:
                schema[row["table_name"]]["primary_key"].append(row["column_name"])

        # Group composite foreign keys by constraint name.
        fks: dict[tuple, dict] = {}
        for row in _show(cur, f"SHOW IMPORTED KEYS IN SCHEMA {qualified}"):
            if row["fk_table_name"] not in schema:
                continue
            key = (row["fk_table_name"], row["fk_name"])
            fk = fks.setdefault(
                key,
                {
                    "columns": [],
                    "referenced_table": row["pk_table_name"],
                    "referenced_columns": [],
                },
            )
            fk["columns"].append(row["fk_column_name"])
            fk["referenced_columns"].append(row["pk_column_name"])
        for (table_name, _), fk in fks.items():
            schema[table_name]["foreign_keys"].append(fk)

    return schema


def refresh_schema() -> None:
    get_database_schema.cache_clear()


def format_schema_for_prompt(schema: dict) -> str:
    """Convert the discovered schema into readable text for the LLM."""
    lines = []

    for table_name, details in schema.items():
        lines.append(f"Table: {table_name}")

        for column in details["columns"]:
            nullable = "NULL" if column["nullable"] else "NOT NULL"
            comment = f" -- {column['comment']}" if column.get("comment") else ""
            lines.append(
                f"  - {column['name']} ({column['type']}, {nullable}){comment}"
            )

        if details["primary_key"]:
            lines.append(f"  Primary Key: {', '.join(details['primary_key'])}")

        for fk in details["foreign_keys"]:
            lines.append(
                f"  Foreign Key: {', '.join(fk['columns'])} -> "
                f"{fk['referenced_table']}({', '.join(fk['referenced_columns'])})"
            )

        lines.append("")

    return "\n".join(lines)


def get_schema_context() -> str:
    """GOLD schema text plus the hand-written business notes, for prompts."""
    context = format_schema_for_prompt(get_database_schema())

    if SCHEMA_NOTES_PATH.exists():
        context += "\n" + SCHEMA_NOTES_PATH.read_text(encoding="utf-8").strip()

    return context
