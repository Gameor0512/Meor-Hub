from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session

from ..auth import COOKIE, CurrentUser, issue_dev_token, upsert_user
from ..config import get_settings
from ..db import get_db
from ..schemas.api import AuthConfigOut, DevLoginIn, UserOut
from ..services.activity import log

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.get("/config", response_model=AuthConfigOut)
def auth_config() -> AuthConfigOut:
    s = get_settings()
    return AuthConfigOut(mode=s.auth_mode, tenantId=s.entra_tenant_id, audience=s.entra_api_audience)


@router.post("/dev-login", response_model=UserOut)
def dev_login(body: DevLoginIn, request: Request, response: Response, db: Annotated[Session, Depends(get_db)]) -> UserOut:
    s = get_settings()
    if s.auth_mode != "dev":
        raise HTTPException(404, "No disponible.")
    if request.headers.get("x-requested-with") != "studio":
        raise HTTPException(403, "Petición rechazada (CSRF).")
    email = body.email.lower()
    claims = {"sub": f"dev:{email}", "email": email, "name": body.name, "roles": list(body.roles)}
    token = issue_dev_token(claims["sub"], email, body.name, claims["roles"])
    response.set_cookie(
        COOKIE, token, httponly=True, samesite="lax", secure=s.cookie_secure, max_age=s.session_hours * 3600, path="/"
    )
    user = upsert_user(db, claims)
    log(db, user, "sesion.inicio", "user", user.id, modo="dev")
    db.commit()
    return UserOut.model_validate(user)


@router.post("/logout", status_code=204, response_model=None)
def logout(response: Response) -> None:
    response.delete_cookie(COOKIE, path="/")


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser) -> UserOut:
    return UserOut.model_validate(user)
