from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    llm_api_key: str = ""
    llm_model: str = "claude-opus-4-8"
    max_context_tokens: int = 400


settings = Settings()
