from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    env: Literal["development", "production", "test"] = "development"
    database_url: str = "postgresql+psycopg://studio:studio@localhost:5432/studio"
    redis_url: str = "redis://localhost:6379/0"

    # Almacenamiento compatible con S3 (MinIO)
    s3_endpoint: str = "http://localhost:9000"
    s3_access_key: str = "studio"
    s3_secret_key: str = "studio-secret"
    s3_bucket: str = "studio-assets"
    s3_region: str = "us-east-1"

    brand_dir: Path = Path(__file__).resolve().parents[2] / "brand"

    # Autenticación
    auth_mode: Literal["dev", "entra"] = "dev"
    secret_key: str = "cambie-esta-clave-en-produccion"
    session_hours: int = 8
    cookie_secure: bool = False
    entra_tenant_id: str | None = None
    entra_api_audience: str | None = None  # p. ej. api://<client-id>

    # Recursos
    max_upload_mb: int = 25

    # IA
    ai_provider: Literal["mock", "disabled"] = "mock"

    def check(self) -> None:
        if self.env == "production":
            if self.auth_mode == "dev":
                raise RuntimeError("AUTH_MODE=dev no está permitido en producción.")
            if self.secret_key.startswith("cambie"):
                raise RuntimeError("Defina SECRET_KEY para producción.")
        if self.auth_mode == "entra" and not (self.entra_tenant_id and self.entra_api_audience):
            raise RuntimeError("AUTH_MODE=entra requiere ENTRA_TENANT_ID y ENTRA_API_AUDIENCE.")


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    s.check()
    return s
