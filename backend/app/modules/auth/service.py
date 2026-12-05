"""Regras de conta, sessão e auditoria. Sem FastAPI: usado pela API e pelo script de contas."""

import hashlib
import re
import secrets
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth import passwords
from app.modules.auth.models import ROLES, AuditEntry, User, UserSession

USERNAME_RE = re.compile(r"^[a-z0-9._-]{3,32}$")

# A validade da sessão só é regravada se o último uso registrado tiver mais que isso:
# evita uma escrita no banco a cada requisição.
SESSION_TOUCH_INTERVAL = timedelta(minutes=1)


class UserError(ValueError):
    """Dado de conta inválido (mensagem pronta para o script)."""


def normalize_username(username: str) -> str:
    return username.strip().lower()


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


# --- contas (script) -------------------------------------------------------------------------

async def get_user(session: AsyncSession, username: str) -> User | None:
    return await session.scalar(select(User).where(User.username == normalize_username(username)))


async def create_user(session: AsyncSession, *, username: str, password: str, role: str,
                      display_name: str | None, now: datetime) -> User:
    username = normalize_username(username)
    if not USERNAME_RE.fullmatch(username):
        raise UserError("usuário deve ter de 3 a 32 caracteres entre a-z, 0-9, ponto, _ e -")
    if role not in ROLES:
        raise UserError(f"papel deve ser um de: {', '.join(ROLES)}")
    try:
        passwords.check_new_password(password)
    except ValueError as exc:
        raise UserError(str(exc)) from None
    if await get_user(session, username) is not None:
        raise UserError(f"usuário {username} já existe")
    user = User(username=username, display_name=(display_name or username).strip()[:64],
                role=role, password_hash=passwords.hash_password(password), active=True,
                created_at=now, password_changed_at=now)
    session.add(user)
    await session.commit()
    return user


async def set_password(session: AsyncSession, user: User, password: str, now: datetime) -> None:
    try:
        passwords.check_new_password(password)
    except ValueError as exc:
        raise UserError(str(exc)) from None
    user.password_hash = passwords.hash_password(password)
    user.password_changed_at = now
    await _end_sessions(session, user)
    await session.commit()


async def set_active(session: AsyncSession, user: User, active: bool) -> None:
    user.active = active
    if not active:
        await _end_sessions(session, user)
    await session.commit()


async def _end_sessions(session: AsyncSession, user: User) -> None:
    await session.execute(delete(UserSession).where(UserSession.user_id == user.id))


# --- login e sessão --------------------------------------------------------------------------

async def authenticate(session: AsyncSession, username: str, password: str) -> User | None:
    """Usuário ativo com a senha certa, ou None (mesmo tempo de resposta nos dois casos)."""
    user = await get_user(session, username)
    usable = user is not None and user.active
    ok = passwords.verify_password(user.password_hash if usable else None, password)
    if not ok or user is None:
        return None
    if passwords.needs_rehash(user.password_hash):
        user.password_hash = passwords.hash_password(password)
    return user


def verify_user_password(user: User, password: str) -> bool:
    return user.active and passwords.verify_password(user.password_hash, password)


async def open_session(session: AsyncSession, user: User, now: datetime,
                       idle: timedelta) -> str:
    """Cria a sessão e devolve o token (só ele vai no cookie; o banco guarda o hash)."""
    token = secrets.token_urlsafe(32)
    await session.execute(delete(UserSession).where(UserSession.user_id == user.id,
                                                    UserSession.expires_at <= now))
    session.add(UserSession(token_hash=_token_hash(token), user_id=user.id, created_at=now,
                            last_used_at=now, expires_at=now + idle))
    return token


async def resolve_session(session: AsyncSession, token: str, now: datetime,
                          idle: timedelta) -> tuple[User, bool] | None:
    """Usuário dono de uma sessão válida e se a validade foi renovada agora (para o cookie)."""
    row = await session.get(UserSession, _token_hash(token))
    if row is None:
        return None
    if row.expires_at <= now:
        await session.delete(row)
        await session.commit()
        return None
    user = await session.get(User, row.user_id)
    if user is None or not user.active:
        return None
    touched = now - row.last_used_at >= SESSION_TOUCH_INTERVAL
    if touched:
        row.last_used_at = now
        row.expires_at = now + idle
        await session.commit()
    return user, touched


async def session_is_valid(session: AsyncSession, token: str, now: datetime) -> bool:
    row = await session.get(UserSession, _token_hash(token), populate_existing=True)
    return row is not None and row.expires_at > now


async def close_session(session: AsyncSession, token: str) -> User | None:
    row = await session.get(UserSession, _token_hash(token))
    if row is None:
        return None
    user = await session.get(User, row.user_id)
    await session.delete(row)
    return user


# --- auditoria -------------------------------------------------------------------------------

def audit(session: AsyncSession, action: str, *, username: str | None, success: bool,
          source_ip: str | None, now: datetime, target: str | None = None,
          detail: dict[str, Any] | None = None) -> None:
    """Acrescenta um registro; quem chama faz o commit junto com o resto da operação."""
    session.add(AuditEntry(at=now, username=(username or None) and username[:64], action=action,
                           target=target, success=success, source_ip=source_ip, detail=detail))
