from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    lora_rank: int = 16
    lora_alpha: int = 32
    epochs: int = 3
    learning_rate: float = 0.0002


settings = Settings()
