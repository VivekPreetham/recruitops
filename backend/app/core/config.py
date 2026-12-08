from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict
from pathlib import Path

ENV_FILE = Path(__file__).resolve().parents[3] / ".env"

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")

    database_url: str
    redis_url: str
    jwt_secret: str
    jwt_algorithm: str = "HS256"
    jwt_access_ttl_minutes: int = 15
    jwt_refresh_ttl_days: int = 7
    cookie_secure: bool = False   # set True in production (HTTPS)
    cors_origins: str = "http://127.0.0.1:5173,http://localhost:5173"

    storage_dir: Path = Path(__file__).resolve().parents[3] / "var" / "storage"
    upload_max_bytes: int = 5 * 1024 * 1024

    llm_provider: str = "groq"
    llm_model: str
    llm_temperature: float = 0.0
    llm_api_key: str


@lru_cache
def get_settings() -> Settings:
    return Settings()


def cors_origin_list() -> list[str]:
    return [o.strip() for o in get_settings().cors_origins.split(",") if o.strip()]