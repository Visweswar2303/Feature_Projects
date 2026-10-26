from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    fallback_dim: int = 256
    rrf_k: int = 60
    hybrid_alpha: float = 0.5      # weight on dense in weighted fusion
    first_stage_k: int = 100
    rerank_top_n: int = 10


settings = Settings()
