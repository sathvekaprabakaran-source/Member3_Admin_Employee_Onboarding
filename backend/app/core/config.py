from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR.parent / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application
    APP_NAME: str = "Member 3 - Admin Dashboard & Employee Onboarding"
    APP_ENV: str = "development"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"

    # Database (PostgreSQL in production, SQLite fallback for standalone dev/test)
    DATABASE_URL: str = "sqlite:///./member3.db"

    # Security / JWT
    JWT_SECRET_KEY: str = "dev-only-insecure-secret-key-change-in-production-64chars-min"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Seed Data
    SEED_SAMPLE_DATA: bool = True
    DEFAULT_ADMIN_EMAIL: str = "admin@enterprise-hr.com"
    DEFAULT_ADMIN_PASSWORD: str = "Admin@2026!"

    # Storage
    STORAGE_DIR: str = str(BASE_DIR / "storage")
    TEMPLATES_DIR: str = str(BASE_DIR / "templates")
    MAX_UPLOAD_SIZE_MB: int = 10
    ALLOWED_EXTENSIONS: str = "pdf,docx,jpg,jpeg,png"

    # CORS
    CORS_ORIGINS: str = "http://localhost:3000,http://localhost:5173,http://127.0.0.1:3000,http://127.0.0.1:5173"

    # Member 1 & Member 2 Integration
    USE_MOCK_INTEGRATIONS: bool = True
    MEMBER1_API_BASE_URL: str = "http://localhost:8001/api/v1"
    MEMBER1_API_KEY: str = ""
    MEMBER2_API_BASE_URL: str = "http://localhost:8002/api/v1"
    MEMBER2_API_KEY: str = ""
    INTEGRATION_TIMEOUT_SECONDS: int = 10
    AUTO_CREATE_ONBOARDING_ON_SELECT: bool = True

    # Optional SMTP
    SMTP_ENABLED: bool = False
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = "noreply@enterprise-hr.local"
    SMTP_USE_TLS: bool = True

    # Company defaults for offer letter templates
    COMPANY_NAME: str = "Enterprise HR Solutions Pvt. Ltd."
    COMPANY_ADDRESS: str = "100 Enterprise Way, Suite 400"
    COMPANY_EMAIL: str = "hr@enterprise-hr.local"
    COMPANY_PHONE: str = "+1-800-555-0199"

    @property
    def allowed_extensions_list(self) -> List[str]:
        return [ext.strip().lower().lstrip(".") for ext in self.ALLOWED_EXTENSIONS.split(",") if ext.strip()]

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def max_upload_size_bytes(self) -> int:
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    @property
    def storage_path(self) -> Path:
        p = Path(self.STORAGE_DIR).resolve()
        (p / "documents").mkdir(parents=True, exist_ok=True)
        (p / "offers").mkdir(parents=True, exist_ok=True)
        return p

    @property
    def templates_path(self) -> Path:
        p = Path(self.TEMPLATES_DIR).resolve()
        p.mkdir(parents=True, exist_ok=True)
        return p


settings = Settings()
