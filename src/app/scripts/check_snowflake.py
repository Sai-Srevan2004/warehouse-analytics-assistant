
"""Check Snowflake connectivity and dynamically discovered schema."""

from app.database.connection import (
    dispose_connection,
    get_connection,
)
from app.database.schema_inspector import get_database_schema


def main():
    try:
        # 1. Verify the active Snowflake session.
        with get_connection().cursor() as cur:
            cur.execute(
                """
                SELECT
                    CURRENT_ROLE(),
                    CURRENT_WAREHOUSE(),
                    CURRENT_DATABASE(),
                    CURRENT_SCHEMA()
                """
            )

            role, warehouse, database, schema = cur.fetchone()

        print("========== SNOWFLAKE CONNECTION ==========")
        print(f"Role      : {role}")
        print(f"Warehouse : {warehouse}")
        print(f"Database  : {database}")
        print(f"Schema    : {schema}")

        # 2. Discover objects from the configured database and schema.
        schema_info = get_database_schema()

        discovered_database = schema_info["database"]
        discovered_schema = schema_info["schema"]
        tables = schema_info["tables"]

        print("\n========== SCHEMA DISCOVERY ==========")
        print(f"Database: {discovered_database}")
        print(f"Schema  : {discovered_schema}")
        print(f"Tables discovered: {len(tables)}")

        # 3. Display metadata for each discovered table.
        total_columns = 0
        total_foreign_keys = 0

        for table_name, details in tables.items():
            column_count = len(details["columns"])
            primary_key_count = len(details["primary_keys"])
            foreign_key_count = len(details["foreign_keys"])

            total_columns += column_count
            total_foreign_keys += foreign_key_count

            print(f"\n{table_name}")
            print(f"  Columns      : {column_count}")
            print(f"  Primary keys : {primary_key_count}")
            print(f"  Foreign keys : {foreign_key_count}")

        # 4. Display summary.
        print("\n========== SUMMARY ==========")
        print(f"Tables       : {len(tables)}")
        print(f"Columns      : {total_columns}")
        print(f"Foreign keys : {total_foreign_keys}")

        if not total_foreign_keys:
            print(
                "\nNo imported foreign keys were discovered. "
                "If relationships are known, provide them through "
                "schema_notes.md or semantic.toml."
            )

        if not tables:
            print(
                "\nWARNING: No tables were discovered. "
                "Check the configured database, schema and role permissions."
            )

    finally:
        dispose_connection()


if __name__ == "__main__":
    main()
