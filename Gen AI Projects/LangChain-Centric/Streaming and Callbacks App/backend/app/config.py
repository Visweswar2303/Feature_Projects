from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    llm_api_key: str = ""
    llm_model: str = "claude-opus-4-8"
    max_tokens: int = 400
    cost_cap_usd: float = 0.05
    rate_limit_per_min: int = 30
    price_per_1k_out: float = 0.015


settings = Settings()
