from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

# Guard limits are design rules, not configuration.
MAX_ROWS = 1000
MAX_RETRIES = 2
PROMPT_ROW_LIMIT = 20  # rows of a result shown to the LLM for explanation


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    SNOWFLAKE_ACCOUNT: str
    SNOWFLAKE_USER: str
    SNOWFLAKE_PASSWORD: SecretStr
    SNOWFLAKE_ROLE: str
    SNOWFLAKE_WAREHOUSE: str = "RETAIL_WH"
    SNOWFLAKE_DATABASE: str = "RETAIL_SUPPLY_CHAIN"
    SNOWFLAKE_SCHEMA: str = "GOLD"
    SNOWFLAKE_STATEMENT_TIMEOUT: int = 30

    LLM_PROVIDER: str = "groq"
    LLM_NAME: str = "llama-3.3-70b-versatile"
    GROQ_API_KEY: SecretStr | None = None
    ANTHROPIC_API_KEY: SecretStr | None = None
    OPENAI_API_KEY: SecretStr | None = None

    BLOCKED_COLUMNS: str="EMAIL,PHONE_NUMBER,SSN,AADHAAR_NUMBER"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
