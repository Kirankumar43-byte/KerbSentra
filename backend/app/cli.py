from __future__ import annotations

import argparse
import asyncio
import getpass
import os
import sys

from app.core.config import get_settings
from app.core.db import async_session_factory, dispose_engine
from app.core.permissions import RoleName
from app.services.audit import write_audit
from app.services.users import create_user
from app.services.users import list_users as service_list_users


def _read_password(password_env: str | None) -> str:
    settings = get_settings()
    if password_env:
        value = os.environ.get(password_env, "")
        if not value:
            raise SystemExit(f"environment variable {password_env} is empty or unset")
    else:
        first = getpass.getpass("Password: ")
        second = getpass.getpass("Confirm password: ")
        if first != second:
            raise SystemExit("passwords do not match")
        value = first
    if not settings.password_min_length <= len(value) <= settings.password_max_length:
        raise SystemExit(
            f"password must contain between {settings.password_min_length} and "
            f"{settings.password_max_length} characters"
        )
    return value


async def _create_user(args: argparse.Namespace) -> int:
    password = _read_password(args.password_env)
    roles = args.role or [RoleName.SUPER_ADMINISTRATOR.value]
    async with async_session_factory() as session:
        user = await create_user(
            session,
            email=args.email,
            display_name=args.display_name,
            password=password,
            role_names=roles,
        )
        await write_audit(
            session,
            action="user.created",
            actor_type="system",
            target_type="user",
            target_id=user.id,
            context={"email": user.email, "roles": sorted(roles), "via": "cli"},
        )
        await session.commit()
        print(f"created operator {user.email} ({user.id})")
    await dispose_engine()
    return 0


async def _list_users() -> int:
    async with async_session_factory() as session:
        users = await service_list_users(session, limit=200)
        for user in users:
            state = "disabled" if user.disabled_at else "active"
            print(f"{user.email}\t{user.display_name}\t{state}\t{','.join(user.roles)}")
    await dispose_engine()
    return 0


async def _list_users_handler(_args: argparse.Namespace) -> int:
    return await _list_users()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="kerbsentra-admin")
    subparsers = parser.add_subparsers(dest="command", required=True)

    create = subparsers.add_parser("create-user", help="create an operator")
    create.add_argument("--email", required=True)
    create.add_argument("--display-name", required=True)
    create.add_argument("--role", action="append")
    create.add_argument(
        "--password-env",
        help="read the password from this environment variable instead of prompting",
    )
    create.set_defaults(handler=_create_user)

    list_users = subparsers.add_parser("list-users", help="list operators")
    list_users.set_defaults(handler=_list_users_handler)
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        result: int = asyncio.run(args.handler(args))
    except KeyboardInterrupt:
        return 130
    return result


if __name__ == "__main__":
    sys.exit(main())
