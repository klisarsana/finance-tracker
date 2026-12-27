from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    database_url: str
    database_url_unpooled: str | None = None
    secret_key: str
    access_token_minutes: int = 15

    llm_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai/"
    llm_api_key: str | None = None
    llm_model: str = "gemini-3.5-flash-lite"
    embedding_model: str = "gemini-embedding-2"
    embedding_dim: int = 1536  # harus <= 2000 untuk index HNSW
    rag_working_dir: str = "./rag_data"


settings = Settings()  # type: ignore[call-arg]
