"""Platform operator admin grants (Telegram username allowlist)."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.models import PlatformAdminUsername, UserAccount


def normalize_telegram_username(raw: str | None) -> str | None:
    if not raw or not str(raw).strip():
        return None
    name = str(raw).strip().lstrip("@").lower()
    return name or None


async def sync_platform_admin_flags(
    session: AsyncSession,
    user: UserAccount,
    username: str | None,
) -> None:
    """If username is in platform_admin_username, set is_admin=True (never auto-revoke)."""
    norm = normalize_telegram_username(username)
    if norm:
        user.telegram_username = norm
    if not norm:
        return
    row = await session.scalar(
        select(PlatformAdminUsername).where(PlatformAdminUsername.username == norm)
    )
    if row is not None:
        user.is_admin = True