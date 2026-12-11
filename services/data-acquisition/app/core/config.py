"""Settings of the data-acquisition service: environment variables, then a local `.env`."""

from pathlib import Path

from platform_kit.settings import ServiceSettings
from pydantic import SecretStr
from pydantic_settings import SettingsConfigDict

_SERVICE_DIR = Path(__file__).resolve().parents[2]


class Settings(ServiceSettings):
    # Resolve this service's .env independently of the shell's working directory. This
    # keeps local token verification aligned with the identity service's service-local key.
    model_config = SettingsConfigDict(env_file=str(_SERVICE_DIR / ".env"), extra="ignore")

    SERVICE_NAME: str = "data-acquisition"
    DB_SCHEMA: str = "data_acquisition"
    AUTH_COOKIE_NAME: str = "x-path-token"
    # The central access document (config/access-control.json in the repository). The image sets
    # ACCESS_CONFIG_PATH=/app/config/access-control.json; mount a ConfigMap over it to change access.
    ACCESS_CONFIG_PATH: str = str(_SERVICE_DIR.parent.parent / "config" / "access-control.json")

    # --- Rate limiting: memory:// counts per process; use redis://... to share counters across replicas ---
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_STORAGE_URI: str = "memory://"

    # --- Background worker (ARQ on Redis): due schedules, occurrences and retries ---
    REDIS_URL: str | None = None

    # --- Business configuration ---
    LLM_API_KEY: SecretStr | None = None
    LLM_BASE_URL: str = "https://api.openai.com/v1"
    LLM_MODEL: str = "gpt-4o-mini"
    LLM_TIMEOUT_SECONDS: float = 30.0
    TAVILY_API_KEY: SecretStr | None = None
    WEB_SEARCH_TIMEOUT_SECONDS: float = 15.0
    YOUTUBE_API_KEY: SecretStr | None = None
    GOOGLE_CSE_API_KEY: SecretStr | None = None
    GOOGLE_CSE_ID: str | None = None
    MEDIA_SEARCH_TIMEOUT_SECONDS: float = 10.0
    GN_BOUNDARY_URL: str | None = None
    GN_BOUNDARY_TIMEOUT_SECONDS: float = 15.0


config = Settings()
