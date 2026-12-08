from app.database.connection import dispose_connection
from app.database.schema_inspector import (
    get_database_schema,
    get_schema_context,
    refresh_schema,
)

EXPECTED_TABLES = {
    "DAILY_SALES_SUMMARY",
    "DIM_CUSTOMER",
    "DIM_DATE",
    "DIM_PRODUCT",
    "DIM_STORE",
    "FACT_SALES",
}


def main():
    refresh_schema()
    schema = get_database_schema()

    print(f"Objects found: {len(schema)}\n")
    for table, details in schema.items():
        print(f"{table}")
        print(f"  columns     : {', '.join(c['name'] for c in details['columns'])}")
        print(f"  primary key : {details['primary_key'] or 'none declared'}")
        for fk in details["foreign_keys"]:
            print(
                f"  foreign key : {fk['columns']} -> "
                f"{fk['referenced_table']}{fk['referenced_columns']}"
            )
        print()

    # Checks
    found = set(schema)
    missing = EXPECTED_TABLES - found
    extra = found - EXPECTED_TABLES

    print("CHECKS")
    print(f"  all expected GOLD objects present : {'PASS' if not missing else f'FAIL, missing {sorted(missing)}'}")
    print(f"  no unexpected objects             : {'PASS' if not extra else f'WARN, extra {sorted(extra)}'}")
    print(f"  every object has columns          : {'PASS' if all(d['columns'] for d in schema.values()) else 'FAIL'}")

    with_comments = sum(1 for d in schema.values() for c in d["columns"] if c["comment"])
    print(f"  columns with comments             : {with_comments}")

    with_fk = sum(1 for d in schema.values() if d["foreign_keys"])
    print(f"  tables with declared foreign keys : {with_fk}")
    if with_fk == 0:
        print("    -> none declared; put join hints in app/config/schema_notes.md")

    print("  cache works                       :", "PASS" if get_database_schema() is schema else "FAIL")

    print("\n--- PROMPT CONTEXT (first 40 lines) ---")
    print("\n".join(get_schema_context().splitlines()))

    dispose_connection()


if __name__ == "__main__":
    main()