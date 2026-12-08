import snowflake.connector
from snowflake.connector import SnowflakeConnection

from app.config.settings import get_settings

_connection: SnowflakeConnection | None = None


def get_connection() -> SnowflakeConnection:
    """Return a cached Snowflake connection, reconnecting if it was closed."""
    global _connection

    if _connection is None or _connection.is_closed():
        s = get_settings()
        _connection = snowflake.connector.connect(
            account=s.SNOWFLAKE_ACCOUNT,
            user=s.SNOWFLAKE_USER,
            password=s.SNOWFLAKE_PASSWORD.get_secret_value(),
            role=s.SNOWFLAKE_ROLE,
            warehouse=s.SNOWFLAKE_WAREHOUSE,
            database=s.SNOWFLAKE_DATABASE,
            schema=s.SNOWFLAKE_SCHEMA,
            login_timeout=30,
            network_timeout=60,
            client_session_keep_alive=True,
            session_parameters={
                "STATEMENT_TIMEOUT_IN_SECONDS": s.SNOWFLAKE_STATEMENT_TIMEOUT,
                "QUERY_TAG": "warehouse-analytics-agent",
            },
        )

    return _connection


def test_database_connection() -> bool:
    try:
        with get_connection().cursor() as cur:
            cur.execute("SELECT 1")
        return True
    except Exception:
        return False


def dispose_connection() -> None:
    global _connection

    if _connection is not None and not _connection.is_closed():
        _connection.close()

    _connection = None
