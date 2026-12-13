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

    ai_provider: str = "gemini"
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-3.5-flash-lite"

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
    )


settings = Settings()
