from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    fallback_dim: int = 256
    neg_topk: int = 20
    temperature: float = 0.05


settings = Settings()
