"""Application settings, read from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")

    environment: Literal["development", "test", "production"] = "development"
    db_host: str = "localhost"
    db_port: int = 5432
    db_user: str
    db_password: SecretStr
    db_name: str

    # Master secret, at least 32 characters, given here or in `app_secret_file`.
    # In development, the file is created when it is missing.
    app_secret: SecretStr | None = None
    app_secret_file: Path = Path(".app-secret")

    access_token_minutes: int = 15
    refresh_token_days: int = 7
    # Without "remember me": the browser forgets the session when it closes.
    short_session_hours: int = 12
    password_reset_minutes: int = 30
    max_failed_logins: int = 5
    lockout_minutes: int = 15

    # Where users open the application. Links in emails start with it.
    public_url: str = "http://localhost:5173"
    # Empty: the platform sends no email, and says so.
    smtp_host: str = ""
    smtp_port: int = 1025
    smtp_user: str = ""
    smtp_password: SecretStr | None = None
    smtp_starttls: bool = False
    mail_from: str = "Trading Floor Simulator <no-reply@trading-floor.example>"

    # False: no download from Yahoo Finance, whose data may not be shown to the
    # public. Prices that are not stored yet are then simulated, and labelled so.
    yahoo_data: bool = True
    # True: the market starts again by itself after its last day. For a site
    # that stays on, where nobody is there to press Restart.
    replay_loop: bool = False

    # Streak days end at midnight here.
    time_zone: str = "Africa/Tunis"

    # The learning assistant. Without a key, it uses prepared answers.
    anthropic_api_key: SecretStr | None = None
    assistant_model: str = "claude-opus-5-6"
    # Questions per user in 24 hours, because a model costs money.
    assistant_daily_questions: int = 60

    @property
    def database_url(self) -> URL:
        return URL.create(
            "postgresql+psycopg",
            username=self.db_user,
            password=self.db_password.get_secret_value(),
            host=self.db_host,
            port=self.db_port,
            database=self.db_name,
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
