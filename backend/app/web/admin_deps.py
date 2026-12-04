from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from fastapi import Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.core.jwt_auth import ADMIN_COOKIE_NAME, decode_admin_session_token
from app.domain.models import UserAccount


@dataclass
class AdminContext:
    user: UserAccount
    display_name: str

    @property
    def user_id(self) -> UUID:
        return self.user.id


async def get_admin_context(
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> AdminContext | None:
    token = request.cookies.get(ADMIN_COOKIE_NAME)
    if not token:
        return None
    try:
        payload = decode_admin_session_token(token)
        user_id = UUID(str(payload["sub"]))
    except Exception:
        return None
    user = await session.get(UserAccount, user_id)
    if user is None or not user.is_admin:
        return None
    return AdminContext(user=user, display_name=str(payload.get("name") or ""))


async def require_platform_admin(
    ctx: AdminContext | None = Depends(get_admin_context),
) -> AdminContext:
    if ctx is None:
        raise HTTPException(status_code=401, detail="authentication required")
    return ctx