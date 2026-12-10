from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    env: Literal["development", "production", "test"] = "development"

    # «server»: Docker (Postgres, Redis, S3, worker). «local»: una sola PC sin Docker
    # (SQLite, archivos en una carpeta, exportación en el mismo proceso); lo usa el
    # lanzador «Abrir Power Meor.pyw» del MEOR Hub.
    run_mode: Literal["server", "local"] = "server"
    data_dir: Path | None = None  # modo local: base de datos y archivos
    frontend_dir: Path | None = None  # modo local: interfaz ya compilada (frontend/dist)
    local_user_id: str = ""  # cuenta de Windows; identifica a la persona aunque cambie su nombre
    local_user_name: str = ""
    local_user_email: str = ""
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
    auth_mode: Literal["dev", "entra", "local"] = "dev"  # local: la persona de Windows, solo en run_mode=local
    secret_key: str = "cambie-esta-clave-en-produccion"
    session_hours: int = 8
    cookie_secure: bool = False
    entra_tenant_id: str | None = None
    entra_api_audience: str | None = None  # p. ej. api://<client-id>

    # Recursos
    max_upload_mb: int = 25

    # Avisos (Fase 4). «none»: solo dentro de la plataforma. «email»: correo por Microsoft
    # Graph (requiere Entra ID con permiso de aplicación Mail.Send y un secreto o certificado).
    # «teams»: tarjeta en un canal de Teams por un flujo de Workflows (URL de webhook).
    notify_channel: Literal["none", "email", "teams"] = "none"
    public_url: str = "http://localhost:5173"  # dirección con la que la gente abre Power Meor
    entra_client_id: str | None = None
    entra_client_secret: str | None = None
    notify_sender: str | None = None  # buzón que envía, p. ej. powermeor@meor.com.mx
    teams_webhook_url: str | None = None

    # IA
    ai_provider: Literal["asistente", "mock", "disabled"] = "asistente"  # Asistente MEOR propio, sin modelos

    @property
    def local(self) -> bool:
        return self.run_mode == "local"

    def check(self) -> None:
        if self.local:
            if self.auth_mode != "local":
                raise RuntimeError("RUN_MODE=local requiere AUTH_MODE=local.")
            if self.data_dir is None:
                raise RuntimeError("RUN_MODE=local requiere DATA_DIR.")
            if self.notify_channel != "none":
                raise RuntimeError("RUN_MODE=local solo admite NOTIFY_CHANNEL=none.")
        elif self.auth_mode == "local":
            raise RuntimeError("AUTH_MODE=local solo está permitido con RUN_MODE=local.")
        if self.env == "production":
            if self.auth_mode == "dev":
                raise RuntimeError("AUTH_MODE=dev no está permitido en producción.")
            if self.secret_key.startswith("cambie"):
                raise RuntimeError("Defina SECRET_KEY para producción.")
        if self.notify_channel == "email" and not (self.entra_tenant_id and self.entra_client_id and self.entra_client_secret and self.notify_sender):
            raise RuntimeError("NOTIFY_CHANNEL=email requiere ENTRA_TENANT_ID, ENTRA_CLIENT_ID, ENTRA_CLIENT_SECRET y NOTIFY_SENDER.")
        if self.notify_channel == "teams" and not self.teams_webhook_url:
            raise RuntimeError("NOTIFY_CHANNEL=teams requiere TEAMS_WEBHOOK_URL.")
        if self.auth_mode == "entra" and not (self.entra_tenant_id and self.entra_api_audience):
            raise RuntimeError("AUTH_MODE=entra requiere ENTRA_TENANT_ID y ENTRA_API_AUDIENCE.")


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    s.check()
    return s
