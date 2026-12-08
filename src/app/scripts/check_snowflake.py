"""Phase 1 check: run with `uv run python -m app.scripts.check_snowflake`."""

from app.database.connection import dispose_connection, get_connection
from app.database.schema_inspector import get_database_schema


def main():
    with get_connection().cursor() as cur:
        cur.execute(
            "SELECT CURRENT_ROLE(), CURRENT_WAREHOUSE(), "
            "CURRENT_DATABASE(), CURRENT_SCHEMA()"
        )
        role, warehouse, database, schema = cur.fetchone()
        print(f"role={role} warehouse={warehouse} database={database} schema={schema}")

    schema_info = get_database_schema()
    print(f"\nGOLD objects visible to this role ({len(schema_info)}):")
    for table, details in schema_info.items():
        fks = len(details["foreign_keys"])
        print(f"  {table}: {len(details['columns'])} columns, {fks} foreign key(s)")

    if not any(d["foreign_keys"] for d in schema_info.values()):
        print(
            "\nNote: no foreign keys declared. Add join hints to "
            "app/config/schema_notes.md so the model knows how to join."
        )

    dispose_connection()


if __name__ == "__main__":
    main()
