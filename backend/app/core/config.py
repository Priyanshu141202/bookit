from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str
    redis_url: str = "redis://127.0.0.1:6380/0"
    secret_key: str = "dev-secret-change-me"
    access_token_minutes: int = 60 * 24
    webhook_secret: str = "dev-webhook-secret"
    env: str = "dev"
    cors_origins: str = "http://localhost:5173"

    booking_hold_minutes: int = 10
    deposit_percent: int = 30
    slot_step_minutes: int = 15
    queue_tasks: bool = True

    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = "noreply@bookit.local"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
