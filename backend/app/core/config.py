from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "JobHunter AI"
    app_env: str = "development"

    secret_key: str = "development-only-change-me"
    algorithm: str = "HS256"

    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7

    database_url: str = (
        "postgresql+psycopg://jobhunter:jobhunter_dev@localhost:5432/jobhunter"
    )
    redis_url: str = "redis://localhost:6379/0"

    upload_dir: str = "/app/uploads"

    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_from: str | None = None
    smtp_use_tls: bool = True

    # Resend (ucretsiz katman, API anahtari ile HTTPS uzerinden gonderim).
    # Tanimliysa SMTP yerine Resend kullanilir.
    resend_api_key: str | None = None
    # Brevo (ucretsiz 300/gun; alan adi gerekmez, tek gonderici dogrulamasi yeterli).
    brevo_api_key: str | None = None
    email_from: str | None = None

    frontend_base_url: str = "http://localhost:5173"

    google_client_id: str | None = None

    ai_provider: str = "gemini"
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-3.5-flash-lite"

    sentry_dsn: str | None = None

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
    )


settings = Settings()
