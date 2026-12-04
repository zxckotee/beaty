from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.core.jwt_auth import ADMIN_COOKIE_NAME, create_admin_session_token
from app.core.settings import get_settings
from app.core.telegram_auth import verify_telegram_login_widget
from app.domain.services.client_service import get_or_create_user_account
from app.domain.services.platform_admin_service import sync_platform_admin_flags
from app.web.admin_deps import AdminContext, require_platform_admin

router = APIRouter(prefix="/auth", tags=["admin-auth"])


class TelegramLoginWidgetBody(BaseModel):
    id: int
    first_name: str = Field(min_length=1, max_length=255)
    auth_date: int
    hash: str = Field(min_length=1, max_length=128)
    last_name: str | None = Field(default=None, max_length=255)
    username: str | None = Field(default=None, max_length=64)
    photo_url: str | None = Field(default=None, max_length=512)


def _set_admin_cookie(response: Response, user_id: UUID, name: str | None) -> None:
    settings = get_settings()
    token = create_admin_session_token(
        user_account_id=user_id,
        name=name,
        days=settings.web_session_days,
    )
    response.set_cookie(
        ADMIN_COOKIE_NAME,
        token,
        max_age=settings.web_session_days * 86400,
        httponly=True,
        samesite="lax",
        secure=settings.web_cookie_secure,
        path="/",
    )


@router.post("/telegram-login")
async def admin_telegram_login(
    body: TelegramLoginWidgetBody,
    response: Response,
    session: AsyncSession = Depends(get_session),
) -> dict[str, str]:
    settings = get_settings()
    token = (settings.platform_bot_token or "").strip()
    if not token:
        raise HTTPException(status_code=503, detail="telegram login is not configured")
    payload = body.model_dump(mode="json", exclude_none=True)
    try:
        verify_telegram_login_widget(payload, token)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    account = await get_or_create_user_account(session, body.id)
    await sync_platform_admin_flags(session, account, body.username)
    if not account.is_admin:
        await session.commit()
        raise HTTPException(status_code=403, detail="admin access denied")

    display = body.first_name
    if body.last_name:
        display = f"{body.first_name} {body.last_name}".strip()
    _set_admin_cookie(response, account.id, display)
    await session.commit()
    return {"state": "authenticated", "redirect": "/admin/"}


@router.get("/me")
async def admin_me(ctx: AdminContext = Depends(require_platform_admin)) -> dict[str, object]:
    return {
        "user_id": str(ctx.user.id),
        "telegram_user_id": ctx.user.telegram_user_id,
        "telegram_username": ctx.user.telegram_username,
        "display_name": ctx.display_name,
        "is_admin": True,
    }