"""Contas do painel (D-021). Única forma de criar e manter usuários.

Exemplos (pasta backend, ou dentro do container com `docker compose exec backend`):
  python -m app.cli create-user ana --role admin --name "Ana"
  python -m app.cli set-password ana
  python -m app.cli disable-user ana | enable-user ana
  python -m app.cli list-users

A senha é pedida no terminal (sem eco). Para automação, `--password-stdin` lê a senha da
entrada padrão. Ela nunca é aceita como argumento: ficaria no histórico do shell.
"""

import argparse
import asyncio
import getpass
import sys

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import SessionFactory, engine, utcnow
from app.modules.auth import service
from app.modules.auth.models import ROLES, User


def _read_password(from_stdin: bool) -> str:
    if from_stdin:
        return sys.stdin.readline().rstrip("\r\n")
    first = getpass.getpass("Senha: ")
    if getpass.getpass("Repita a senha: ") != first:
        raise service.UserError("as senhas não conferem")
    return first


async def _existing(session: AsyncSession, username: str) -> User:
    user = await service.get_user(session, username)
    if user is None:
        raise service.UserError(f"usuário {service.normalize_username(username)} não existe")
    return user


async def _run(args: argparse.Namespace) -> str:
    async with SessionFactory() as session:
        match args.command:
            case "create-user":
                password = _read_password(args.password_stdin)
                user = await service.create_user(session, username=args.username,
                                                 password=password, role=args.role,
                                                 display_name=args.name, now=utcnow())
                return f"usuário {user.username} ({user.role}) criado"
            case "set-password":
                user = await _existing(session, args.username)
                await service.set_password(session, user, _read_password(args.password_stdin),
                                           utcnow())
                return f"senha de {user.username} trocada; sessões abertas encerradas"
            case "disable-user" | "enable-user":
                user = await _existing(session, args.username)
                await service.set_active(session, user, args.command == "enable-user")
                return f"{user.username}: {'ativo' if user.active else 'desativado'}"
            case "list-users":
                users = (await session.scalars(select(User).order_by(User.username))).all()
                return "\n".join(f"{u.username:<16} {u.role:<8} "
                                 f"{'ativo' if u.active else 'desativado':<11} {u.display_name}"
                                 for u in users) or "(nenhum usuário)"
    raise AssertionError(args.command)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m app.cli", description="Contas do painel")
    sub = parser.add_subparsers(dest="command", required=True)
    create = sub.add_parser("create-user", help="cria um usuário")
    create.add_argument("username")
    create.add_argument("--role", choices=ROLES, required=True)
    create.add_argument("--name", help="nome exibido (padrão: o usuário)")
    create.add_argument("--password-stdin", action="store_true")
    setpw = sub.add_parser("set-password", help="troca a senha e encerra as sessões")
    setpw.add_argument("username")
    setpw.add_argument("--password-stdin", action="store_true")
    for name in ("disable-user", "enable-user"):
        sub.add_parser(name).add_argument("username")
    sub.add_parser("list-users")
    return parser


async def _main(args: argparse.Namespace) -> str:
    try:
        return await _run(args)
    finally:
        await engine.dispose()


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        print(asyncio.run(_main(args)))
    except service.UserError as exc:
        print(f"erro: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
