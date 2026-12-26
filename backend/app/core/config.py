from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Environment-backed settings. Secrets come from the process environment."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore", populate_by_name=True)

    service_name: str = "gd-os"
    product_name: str = "Gamers District Operating System"
    cafe_timezone: str = "Asia/Kolkata"
    log_level: str = "info"
    database_url: str = "postgresql+psycopg://gdos:change-me@localhost:5432/gdos"
    jwt_secret: str = "change-me"
    jwt_ttl_hours: int = 12
    admin_username: str = Field(default="admin", validation_alias="GD_OS_ADMIN_USERNAME")
    admin_password: str = Field(default="change-me", validation_alias="GD_OS_ADMIN_PASSWORD")
    login_attempt_limit: int = 5
    login_window_seconds: int = 300
    venue_secret_key: str = Field(default="", validation_alias="VENUE_SECRET_KEY")
    save_root: str = Field(default="", validation_alias="GD_OS_SAVE_ROOT")
    checkout_timeout_seconds: int = 900
    cafe_lan_host: str = Field(default="", validation_alias="CAFE_LAN_HOST")
    google_client_id: str = Field(default="", validation_alias="GOOGLE_CLIENT_ID")
    smtp_host: str = Field(default="", validation_alias="SMTP_HOST")
    smtp_port: int = Field(default=587, validation_alias="SMTP_PORT")
    smtp_user: str = Field(default="", validation_alias="SMTP_USER")
    smtp_password: str = Field(default="", validation_alias="SMTP_PASSWORD")
    smtp_from: str = Field(default="", validation_alias="SMTP_FROM")
    smtp_tls: bool = Field(default=True, validation_alias="SMTP_TLS")
    public_base_url: str = Field(default="", validation_alias="PUBLIC_BASE_URL")


def get_settings() -> Settings:
    return Settings()
