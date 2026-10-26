from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    llm_api_key: str = ""
    llm_model: str = "claude-opus-4-8"
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    fallback_dim: int = 256
    max_rows: int = 50
    max_repairs: int = 2


settings = Settings()
