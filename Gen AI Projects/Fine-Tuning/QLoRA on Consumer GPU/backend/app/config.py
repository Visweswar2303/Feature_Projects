from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    quant_bits: int = 4
    lora_rank: int = 16
    gpu_vram_gb: int = 12
    seq_len: int = 512
    batch_size: int = 4


settings = Settings()
