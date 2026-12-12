from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", case_sensitive=False)

    app_env: str = "development"
    dev_auth_bypass: bool = False
    dev_auth_email: str | None = None
    allowed_user_emails: set[str] = Field(default_factory=set)
    max_upload_bytes: int = 10 * 1024 * 1024
    database_url: str = "sqlite:///./billa.db"
    entra_tenant_id: str | None = None
    entra_client_id: str | None = None
    entra_audience: str | None = None
    entra_issuer: str | None = None
    foundry_project_endpoint: str | None = None
    foundry_model_deployment: str | None = None
    foundry_api_key: str | None = None

    @field_validator("allowed_user_emails", mode="before")
    @classmethod
    def normalize_emails(cls, value: object) -> set[str]:
        if isinstance(value, str):
            return {email.strip().lower() for email in value.split(",") if email.strip()}
        if isinstance(value, (set, list, tuple)):
            return {str(email).strip().lower() for email in value if str(email).strip()}
        return set()

    def validate_production(self) -> None:
        if self.app_env == "production" and self.dev_auth_bypass:
            raise ValueError("DEV_AUTH_BYPASS must be false in production")
        if self.app_env == "production" and not self.allowed_user_emails:
            raise ValueError("ALLOWED_USER_EMAILS must be configured in production")


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.validate_production()
    return settings
