"""Autenticación y roles.

Tres modos:
  - dev:   inicio de sesión de prueba (solo desarrollo). La API emite un JWT propio
           en una cookie HttpOnly.
  - local: modo local de una sola PC (RUN_MODE=local, solo en 127.0.0.1). La persona
           es la cuenta de Windows que abrió la plataforma, con todos los permisos.
  - entra: Microsoft Entra ID (OIDC). El frontend obtiene el token con MSAL y lo
           envía como Bearer; la API valida firma, emisor y audiencia contra las
           llaves públicas del tenant. Los roles vienen del claim `roles`
           (roles de aplicación Studio.Admin, Studio.Brand, Studio.Editor, Studio.Reader).

Protección CSRF: la cookie es SameSite=Lax y toda petición que modifica datos
debe incluir el encabezado X-Requested-With.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from enum import Enum
from functools import lru_cache
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import get_settings
from .db import get_db
from .models import User

COOKIE = "studio_session"


class Role(str, Enum):
    admin = "admin"
    brand = "marca"
    editor = "editor"
    reader = "lector"


ENTRA_ROLE_MAP = {
    "Studio.Admin": Role.admin,
    "Studio.Brand": Role.brand,
    "Studio.Editor": Role.editor,
    "Studio.Reader": Role.reader,
}

# Qué incluye cada rol (jerarquía simple).
ROLE_IMPLIES: dict[Role, set[Role]] = {
    Role.admin: {Role.admin, Role.brand, Role.editor, Role.reader},
    Role.brand: {Role.brand, Role.editor, Role.reader},
    Role.editor: {Role.editor, Role.reader},
    Role.reader: {Role.reader},
}


def effective_roles(roles: list[str]) -> set[Role]:
    out: set[Role] = set()
    for r in roles:
        try:
            out |= ROLE_IMPLIES[Role(r)]
        except ValueError:
            continue
    return out


def issue_dev_token(external_id: str, email: str, name: str, roles: list[str]) -> str:
    s = get_settings()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": external_id,
        "email": email,
        "name": name,
        "roles": roles,
        "iat": now,
        "exp": now + timedelta(hours=s.session_hours),
        "iss": "presentation-studio-dev",
    }
    return jwt.encode(payload, s.secret_key, algorithm="HS256")


@lru_cache
def _jwks_client(tenant: str) -> jwt.PyJWKClient:
    return jwt.PyJWKClient(f"https://login.microsoftonline.com/{tenant}/discovery/v2.0/keys")


def _decode(token: str) -> dict:
    s = get_settings()
    try:
        if s.auth_mode == "dev":
            return jwt.decode(token, s.secret_key, algorithms=["HS256"], issuer="presentation-studio-dev")
        key = _jwks_client(s.entra_tenant_id).get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token,
            key.key,
            algorithms=["RS256"],
            audience=s.entra_api_audience,
            issuer=f"https://login.microsoftonline.com/{s.entra_tenant_id}/v2.0",
        )
        claims["sub"] = f"entra:{claims['oid']}"
        claims["email"] = claims.get("preferred_username") or claims.get("email") or ""
        claims["roles"] = [ENTRA_ROLE_MAP[r].value for r in claims.get("roles", []) if r in ENTRA_ROLE_MAP]
        return claims
    except jwt.PyJWTError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sesión inválida o vencida.") from exc


def _token_from(request: Request) -> str | None:
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:]
    return request.cookies.get(COOKIE)


def local_claims() -> dict:
    s = get_settings()
    name = s.local_user_name.strip() or "Usuario MEOR"
    email = s.local_user_email.strip().lower()
    ident = (s.local_user_id.strip() or email or name).lower()
    return {"sub": f"local:{ident}", "email": email, "name": name, "roles": [Role.admin.value]}


def current_user(request: Request, db: Annotated[Session, Depends(get_db)]) -> User:
    local = get_settings().auth_mode == "local"
    token = None if local else _token_from(request)
    if not local and not token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Inicie sesión.")
    if request.method not in ("GET", "HEAD", "OPTIONS") and request.headers.get("x-requested-with") != "studio":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Petición rechazada (CSRF).")
    return upsert_user(db, local_claims() if local else _decode(token))


def upsert_user(db: Session, claims: dict) -> User:
    """Crea o actualiza el usuario a partir de los claims validados del token."""
    user = db.scalar(select(User).where(User.external_id == claims["sub"]))
    if user is None:
        user = User(
            external_id=claims["sub"],
            email=claims.get("email", ""),
            display_name=claims.get("name") or claims.get("email", ""),
            roles=claims.get("roles", []),
            active=True,
        )
        db.add(user)
    else:
        user.roles = claims.get("roles", [])
        if claims.get("name"):
            user.display_name = claims["name"]
    if not user.active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Usuario desactivado.")
    user.last_login_at = datetime.now(timezone.utc)
    db.commit()
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def has_role(user: User, role: Role) -> bool:
    return role in effective_roles(user.roles)


def require(role: Role):
    def dep(user: CurrentUser) -> User:
        if not has_role(user, role):
            raise HTTPException(status.HTTP_403_FORBIDDEN, f"Se requiere el rol {role.value}.")
        return user

    return dep
