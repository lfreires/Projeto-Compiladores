from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session, utcnow
from app.modules.auth import service
from app.modules.auth.deps import (
    COOKIE_NAME,
    clear_session_cookie,
    client_ip,
    current_user,
    get_limiter,
    require_admin,
    session_idle,
    set_session_cookie,
)
from app.modules.auth.limiter import AttemptLimiter, ip_key, user_key
from app.modules.auth.models import AuditEntry, User
from app.modules.auth.passwords import MAX_PASSWORD_LENGTH

router = APIRouter(prefix="/api", tags=["auth"])

INVALID_CREDENTIALS = "Usuário ou senha inválidos."


class LoginIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=MAX_PASSWORD_LENGTH)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    username: str
    display_name: str
    role: str  # admin | morador


class TooManyAttempts(BaseModel):
    detail: str
    retry_after_s: int


class AuditOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    at: datetime
    username: str | None
    action: str
    target: str | None
    success: bool
    source_ip: str | None
    detail: dict[str, Any] | None


def too_many_attempts(retry_after_s: int) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        headers={"Retry-After": str(retry_after_s)},
        content={"detail": "Muitas tentativas. Aguarde para tentar de novo.",
                 "retry_after_s": retry_after_s})


@router.post("/auth/login", response_model=UserOut,
             responses={401: {"description": "Usuário ou senha inválidos"},
                        429: {"model": TooManyAttempts}})
async def login(body: LoginIn, request: Request, response: Response,
                session: AsyncSession = Depends(get_session),
                limiter: AttemptLimiter = Depends(get_limiter)) -> User | JSONResponse:
    now, ip = utcnow(), client_ip(request)
    username = service.normalize_username(body.username)
    keys = (user_key(username), ip_key(ip))
    wait = limiter.begin(*keys)
    if wait:
        service.audit(session, "login_blocked", username=username, success=False, source_ip=ip,
                      now=now, detail={"retry_after_s": wait})
        await session.commit()
        return too_many_attempts(wait)

    try:
        user = await service.authenticate(session, username, body.password)
    except BaseException:
        limiter.end(*keys, failed=False)  # erro do servidor não é senha errada
        raise
    limiter.end(*keys, failed=user is None)
    if user is None:
        service.audit(session, "login_failed", username=username, success=False, source_ip=ip,
                      now=now)
        await session.commit()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, INVALID_CREDENTIALS)

    limiter.reset(user_key(username))
    token = await service.open_session(session, user, now, session_idle())
    service.audit(session, "login", username=user.username, success=True, source_ip=ip, now=now)
    await session.commit()
    set_session_cookie(response, token)
    return user


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(request: Request, session: AsyncSession = Depends(get_session)) -> Response:
    """Encerra a sessão do cookie (se houver) e apaga o cookie. Sempre 204."""
    token = request.cookies.get(COOKIE_NAME)
    if token:
        user = await service.close_session(session, token)
        if user is not None:
            service.audit(session, "logout", username=user.username, success=True,
                          source_ip=client_ip(request), now=utcnow())
        await session.commit()
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    clear_session_cookie(response)
    return response


@router.get("/auth/me", response_model=UserOut, responses={401: {"description": "Sem sessão"}})
async def me(user: User = Depends(current_user)) -> User:
    return user


@router.get("/audit", response_model=list[AuditOut], tags=["audit"],
            responses={401: {"description": "Sem sessão"}, 403: {"description": "Não é admin"}})
async def list_audit(limit: int = Query(50, ge=1, le=500),
                     _: User = Depends(require_admin),
                     session: AsyncSession = Depends(get_session)) -> list[AuditEntry]:
    query = select(AuditEntry).order_by(AuditEntry.at.desc(), AuditEntry.id.desc()).limit(limit)
    return list((await session.scalars(query)).all())
