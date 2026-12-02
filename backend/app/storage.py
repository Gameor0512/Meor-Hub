"""Almacenamiento de objetos compatible con S3 (MinIO On-Premise)."""

from __future__ import annotations

from functools import lru_cache
from typing import Protocol

import boto3
from botocore.client import Config
from botocore.exceptions import ClientError

from .config import get_settings


class ObjectStore(Protocol):
    def put(self, key: str, data: bytes, content_type: str) -> None: ...
    def get(self, key: str) -> bytes: ...
    def exists(self, key: str) -> bool: ...
    def ping(self) -> bool: ...


class S3Store:
    def __init__(self) -> None:
        s = get_settings()
        self.bucket = s.s3_bucket
        self.client = boto3.client(
            "s3",
            endpoint_url=s.s3_endpoint,
            aws_access_key_id=s.s3_access_key,
            aws_secret_access_key=s.s3_secret_key,
            region_name=s.s3_region,
            config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
        )

    def ensure_bucket(self, attempts: int = 20, wait_s: float = 1.5) -> None:
        """Crea el bucket si falta. Reintenta porque el gateway S3 puede tardar en
        quedar listo después de que el contenedor reporta salud."""
        import time

        last: Exception | None = None
        for _ in range(attempts):
            try:
                self.client.head_bucket(Bucket=self.bucket)
                return
            except ClientError as exc:
                code = exc.response.get("Error", {}).get("Code")
                if code in ("404", "NoSuchBucket", "NotFound"):
                    self.client.create_bucket(Bucket=self.bucket)
                    return
                last = exc
            except Exception as exc:  # conexión rechazada mientras arranca
                last = exc
            time.sleep(wait_s)
        raise RuntimeError(f"No fue posible conectar con el almacenamiento S3: {last}")

    def put(self, key: str, data: bytes, content_type: str) -> None:
        self.client.put_object(Bucket=self.bucket, Key=key, Body=data, ContentType=content_type)

    def get(self, key: str) -> bytes:
        return self.client.get_object(Bucket=self.bucket, Key=key)["Body"].read()

    def exists(self, key: str) -> bool:
        try:
            self.client.head_object(Bucket=self.bucket, Key=key)
            return True
        except ClientError:
            return False

    def ping(self) -> bool:
        try:
            self.client.head_bucket(Bucket=self.bucket)
            return True
        except Exception:
            return False


class MemoryStore:
    """Para pruebas."""

    def __init__(self) -> None:
        self.data: dict[str, tuple[bytes, str]] = {}

    def put(self, key: str, data: bytes, content_type: str) -> None:
        self.data[key] = (data, content_type)

    def get(self, key: str) -> bytes:
        return self.data[key][0]

    def exists(self, key: str) -> bool:
        return key in self.data

    def ping(self) -> bool:
        return True


@lru_cache
def get_store() -> ObjectStore:
    return S3Store()
