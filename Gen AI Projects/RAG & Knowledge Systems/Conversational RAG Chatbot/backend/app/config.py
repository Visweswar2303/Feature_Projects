from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    llm_api_key: str = ""
    llm_model: str = "claude-opus-4-8"
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    fallback_dim: int = 256
    history_token_cap: int = 800
    refusal_threshold: float = 0.1
    rerank_top_n: int = 4
    rrf_k: int = 60


settings = Settings()
