"""Almacenamiento de objetos compatible con S3 (MinIO On-Premise) o, en modo local,
una carpeta de la PC."""

from __future__ import annotations

import os
import tempfile
from functools import lru_cache
from pathlib import Path
from typing import Protocol

from .config import get_settings


class ObjectStore(Protocol):
    def put(self, key: str, data: bytes, content_type: str) -> None: ...
    def get(self, key: str) -> bytes: ...
    def exists(self, key: str) -> bool: ...
    def ping(self) -> bool: ...


class S3Store:
    def __init__(self) -> None:
        import boto3
        from botocore.client import Config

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

        from botocore.exceptions import ClientError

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
        from botocore.exceptions import ClientError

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


class LocalStore:
    """Modo local: cada objeto es un archivo dentro de una carpeta (la llave es su ruta
    relativa, p. ej. «assets/ab/ab12….png»)."""

    def __init__(self, root: Path) -> None:
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        parts = [p for p in key.replace("\\", "/").split("/") if p]
        if not parts or any(p in (".", "..") or ":" in p for p in parts):
            raise ValueError(f"Llave de almacenamiento inválida: {key!r}")
        path = self.root.joinpath(*parts)
        if self.root not in path.parents:
            raise ValueError(f"Llave de almacenamiento inválida: {key!r}")
        return path

    def put(self, key: str, data: bytes, content_type: str) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tmp-")
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(data)
            os.replace(tmp, path)
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise

    def get(self, key: str) -> bytes:
        try:
            return self._path(key).read_bytes()
        except FileNotFoundError as exc:
            raise KeyError(key) from exc

    def exists(self, key: str) -> bool:
        try:
            return self._path(key).is_file()
        except ValueError:
            return False

    def ping(self) -> bool:
        return self.root.is_dir() and os.access(self.root, os.W_OK)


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
    s = get_settings()
    if s.local:
        assert s.data_dir is not None
        return LocalStore(s.data_dir / "archivos")
    return S3Store()
