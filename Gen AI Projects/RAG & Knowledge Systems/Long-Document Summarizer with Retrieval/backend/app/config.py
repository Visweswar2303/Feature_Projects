from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    llm_api_key: str = ""
    llm_model: str = "claude-opus-4-8"
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    fallback_dim: int = 256
    parent_tokens: int = 80
    child_tokens: int = 30
    mmr_lambda: float = 0.5
    faithfulness_threshold: float = 0.4


settings = Settings()
