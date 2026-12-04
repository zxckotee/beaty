import pytest
from sqlalchemy import select

from app.domain.models import PlatformAdminUsername, UserAccount
from app.domain.services.platform_admin_service import normalize_telegram_username, sync_platform_admin_flags


def test_normalize_username():
    assert normalize_telegram_username("@Zad1ra_B0b") == "zad1ra_b0b"


@pytest.mark.asyncio
async def test_sync_admin_grant(session):
    session.add(PlatformAdminUsername(username="testadmin"))
    user = UserAccount(telegram_user_id=999001, is_admin=False)
    session.add(user)
    await session.flush()
    await sync_platform_admin_flags(session, user, "testadmin")
    assert user.is_admin is True
    assert user.telegram_username == "testadmin"


@pytest.mark.asyncio
async def test_sync_no_revoke(session):
    user = UserAccount(telegram_user_id=999002, is_admin=True, telegram_username="boss")
    session.add(user)
    await session.flush()
    await sync_platform_admin_flags(session, user, "random_user")
    assert user.is_admin is True
    refreshed = await session.scalar(select(UserAccount).where(UserAccount.telegram_user_id == 999002))
    assert refreshed is not None
    assert refreshed.is_admin is True