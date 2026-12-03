"""Central application settings (12-factor: everything overridable via env vars / .env)."""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "NorthSar Contract Lifecycle API"
    api_prefix: str = "/api"
    database_url: str = "postgresql+psycopg://clm:clm@localhost:5433/clm"  # docker compose db

    jwt_secret: str = "dev-only-secret-change-me-in-production-0123456789"
    jwt_algorithm: str = "HS256"
    jwt_expiry_minutes: int = 480

    cors_origins: list[str] = ["http://localhost:5173"]
    demo_mode: bool = True  # exposes demo-user picker on login screen

    document_store_path: str = "./document_store"
    embedding_dim: int = 384

    # Renewal alerting
    renewal_alert_thresholds: list[int] = [90, 60, 30]
    alert_scan_interval_hours: int = 24
    notice_risk_window_days: int = 14

    # Integrations (stubs in MVP)
    teams_webhook_url: str | None = None
    teams_channel_base_url: str = "https://teams.example/northsar/contracts"


settings = Settings()
