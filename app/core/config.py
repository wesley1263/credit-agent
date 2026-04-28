from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    openai_api_key: str = ""
    openai_embedding_model: str = "text-embedding-3-small"
    openai_chat_model: str = "gpt-4o-mini"

    langchain_tracing_v2: bool = False
    langchain_api_key: str = ""
    langchain_project: str = "credit-agent-demo"

    chroma_host: str = "localhost"
    chroma_port: int = 8001
    chroma_collection: str = "contratos"

    app_env: str = "development"
    log_level: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    return Settings()
