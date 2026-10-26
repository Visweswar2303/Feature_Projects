"""Configuration via environment (.env). Safe defaults so the app runs out of the box.
Add your Anthropic key as LLM_API_KEY in .env to enable live Claude generation."""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # LLM (Anthropic Claude) — live generation when set
    llm_api_key: str = ""
    llm_model: str = "claude-opus-4-8"

    # Embeddings — local sentence-transformers model
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    fallback_dim: int = 256          # used only if the ST model can't load

    # Retrieval + guardrail thresholds
    refusal_threshold: float = 0.25
    faithfulness_threshold: float = 0.4
    max_context_tokens: int = 2000
    first_stage_k: int = 50
    rerank_top_n: int = 6
    rrf_k: int = 60


settings = Settings()
