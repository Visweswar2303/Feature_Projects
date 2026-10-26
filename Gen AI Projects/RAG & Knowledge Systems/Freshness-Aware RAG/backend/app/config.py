from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    llm_api_key: str = ""
    llm_model: str = "claude-opus-4-8"
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    fallback_dim: int = 256
    decay_lambda: float = 0.02           # per-day exponential decay
    freshness_threshold_days: int = 365
    trust_floor: float = 0.3


settings = Settings()
