"""Dependências FastAPI: quem está chamando e o que pode fazer."""

from datetime import timedelta

from fastapi import Depends, HTTPException, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import get_session, utcnow
from app.modules.auth import service
from app.modules.auth.limiter import AttemptLimiter
from app.modules.auth.models import User

COOKIE_NAME = "perimeter_session"
COOKIE_PATH = "/api"

_limiter = AttemptLimiter()


def get_limiter() -> AttemptLimiter:
    """Limite de tentativas do processo (substituído nos testes)."""
    return _limiter


def session_idle() -> timedelta:
    return timedelta(hours=get_settings().session_idle_hours)


def client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


def set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(COOKIE_NAME, token, max_age=int(session_idle().total_seconds()),
                        path=COOKIE_PATH, httponly=True, samesite="strict",
                        secure=get_settings().session_cookie_secure)


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(COOKIE_NAME, path=COOKIE_PATH, httponly=True, samesite="strict",
                           secure=get_settings().session_cookie_secure)


async def current_user(request: Request, response: Response,
                       session: AsyncSession = Depends(get_session)) -> User:
    """Usuário da sessão do cookie; 401 se não houver sessão válida."""
    token = request.cookies.get(COOKIE_NAME)
    resolved = await service.resolve_session(session, token, utcnow(), session_idle()) \
        if token else None
    if resolved is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "não autenticado")
    user, renewed = resolved
    if renewed:
        set_session_cookie(response, token)
    return user


async def require_admin(user: User = Depends(current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "acesso restrito ao admin")
    return user
