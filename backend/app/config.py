"""Carga de configuración desde .env (nunca se expone al frontend)."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    # OpenRouter (compatible con OpenAI)
    openrouter_api_key: str = ""
    openrouter_model: str = "openrouter/free"
    # Modelos que se prueban en orden si el principal falla (429/404/5xx),
    # típico de los modelos gratuitos
    openrouter_fallback_models: str = "nvidia/nemotron-3.5-lightning:free,google/gemma-4-31b-it:free"
    openrouter_base_url: str = "https://openrouter.ai/api/v1"

    # Google Calendar
    google_credentials_path: str = "./credentials/gcal_client_secret.json"
    google_token_path: str = "./data/token.json"
    google_calendar_id: str = "primary"
    google_scopes: str = "https://www.googleapis.com/auth/calendar.readonly"

    # Notion
    notion_api_key: str = ""
    notion_habits_database_id: str = ""

    # App
    database_path: str = "./data/friendly.db"
    # Vacío = SQLite local. Con URL = Postgres (Supabase) → modo Vercel.
    database_url: str = ""
    allowed_origin: str = "http://localhost:5173"
    port: int = 8000
    # Presente ("1") cuando corre en Vercel
    vercel: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
