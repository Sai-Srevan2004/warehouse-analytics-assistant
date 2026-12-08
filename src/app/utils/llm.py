from app.config.settings import get_settings


def _key(secret, name: str) -> str:
    if secret is None:
        raise RuntimeError(f"{name} is not set in the environment.")
    return secret.get_secret_value()


def get_llm():
    """Chat model chosen by LLM_PROVIDER (groq by default)."""
    s = get_settings()
    provider = s.LLM_PROVIDER.lower()

    if provider == "groq":
        from langchain_groq import ChatGroq

        return ChatGroq(
            model=s.LLM_NAME,
            temperature=0,
            api_key=_key(s.GROQ_API_KEY, "GROQ_API_KEY"),
        )

    
    raise ValueError(f"Unsupported LLM_PROVIDER: {s.LLM_PROVIDER}")
