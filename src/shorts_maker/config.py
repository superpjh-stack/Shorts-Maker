"""Application configuration via environment variables."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # YouTube API
    youtube_api_key: str = ""
    youtube_client_secrets_path: str = "./secrets/client_secret.json"
    youtube_token_path: str = "./secrets/youtube_token.json"

    # Claude AI
    anthropic_api_key: str = ""

    # Database
    database_url: str = "sqlite+aiosqlite:///./data/shorts_maker.db"

    # Storage
    download_dir: str = "./data/downloads"
    output_dir: str = "./data/outputs"

    # Whisper
    whisper_model_size: str = "base"

    # App
    app_env: str = "development"
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    frontend_url: str = "http://localhost:3000"

    def ensure_dirs(self) -> None:
        """Create required data directories if they don't exist."""
        Path(self.download_dir).mkdir(parents=True, exist_ok=True)
        Path(self.output_dir).mkdir(parents=True, exist_ok=True)


settings = Settings()


def get_settings() -> Settings:
    """Return the global settings singleton."""
    return settings
