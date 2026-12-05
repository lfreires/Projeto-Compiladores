"""Dependências FastAPI: quem está chamando e o que pode fazer."""

from datetime import timedelta

from fastapi import Depends, HTTPException, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.config import get_settings
from app.core.db import get_session, utcnow
from app.modules.auth import service
from app.modules.auth.limiter import AttemptLimiter
from app.modules.auth.models import User

COOKIE_NAME = "perimeter_session"
COOKIE_PATH = "/api"
# Token cuja validade foi renovada nesta requisição; o middleware põe o cookie na resposta.
RENEWED_TOKEN = "renewed_session_token"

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


async def authenticate(request: Request, session: AsyncSession) -> User:
    """Usuário da sessão do cookie; 401 se não houver sessão válida."""
    token = request.cookies.get(COOKIE_NAME)
    resolved = (await service.resolve_session(session, token, utcnow(), session_idle())
                if token else None)
    if resolved is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "não autenticado")
    user, renewed = resolved
    if renewed:
        setattr(request.state, RENEWED_TOKEN, token)
    return user


async def current_user(request: Request, session: AsyncSession = Depends(get_session)) -> User:
    return await authenticate(request, session)


async def current_user_brief(
        request: Request,
        session: AsyncSession = Depends(get_session, scope="function")) -> User:
    """Como current_user, mas devolve a conexão do banco antes da resposta (stream SSE)."""
    return await authenticate(request, session)


class SessionCookieRenewal:
    """Middleware ASGI: leva a renovação da sessão para a resposta que de fato sai.

    Rotas que devolvem a própria resposta (403, 409, 429), erros e o stream SSE não passam pelo
    Response injetado; sem isto o banco renovaria a validade e o cookie não.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        state = scope.setdefault("state", {})

        async def send_with_cookie(message: Message) -> None:
            token = state.get(RENEWED_TOKEN)
            if message["type"] == "http.response.start" and token:
                carrier = Response()
                set_session_cookie(carrier, token)
                cookies = [h for h in carrier.raw_headers if h[0] == b"set-cookie"]
                message["headers"] = [*message.get("headers", []), *cookies]
            await send(message)

        await self.app(scope, receive, send_with_cookie)


async def require_admin(user: User = Depends(current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "acesso restrito ao admin")
    return user
