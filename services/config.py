"""Central configuration, loaded from environment / .env."""
from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # OpenAI
    openai_api_key: str = ""
    openai_chat_model: str = "gpt-4"
    openai_embed_model: str = "text-embedding-3-small"

    # ChromaDB
    chroma_persist_dir: str = "./vector-store/chromadb"

    # Retrieval tuning
    rag_top_k: int = 5
    rag_fetch_k: int = 20
    rag_use_mmr: bool = True
    rag_mmr_lambda: float = 0.5

    # API
    api_host: str = "0.0.0.0"
    api_port: int = 8000

    # Offline mode: run with no OpenAI calls (fake embedder + templated answers)
    offline_mode: bool = True


settings = Settings()
