import asyncio
import logging
from datetime import UTC, datetime

from sqlalchemy import case, select

from app.core.db import SessionLocal
from app.domain.models import Notification, NotificationStatus, NotificationType
from app.workers.telegram_sender import send_notification

logger = logging.getLogger(__name__)


async def process_due_notifications(batch_size: int = 50) -> int:
    processed = 0
    async with SessionLocal() as session:
        send_order = case(
            (Notification.notification_type == NotificationType.BOOKING_CONFIRMED.value, 0),
            (Notification.notification_type == NotificationType.BOOKING_CANCELLED.value, 1),
            else_=2,
        )
        rows = (
            await session.scalars(
                select(Notification)
                .where(
                    Notification.status == NotificationStatus.PENDING.value,
                    Notification.send_at <= datetime.now(UTC),
                )
                .order_by(Notification.send_at, send_order)
                .limit(batch_size)
                .with_for_update(skip_locked=True)
            )
        ).all()
        for n in rows:
            await send_notification(session, n)
            processed += 1
        await session.commit()
    return processed


async def scheduler_loop(interval_seconds: int = 60) -> None:
    tick = 0
    while True:
        try:
            count = await process_due_notifications()
            if count:
                logger.info("sent notifications batch=%s", count)
            tick += 1
            if tick % 60 == 0:
                from app.workers.webhook_health import check_tenant_webhooks

                await check_tenant_webhooks()
            if tick % 60 == 5:
                from app.workers.subscription_jobs import run_subscription_daily_pass

                sub = await run_subscription_daily_pass()
                if sub:
                    logger.info("subscription daily pass updated=%s", sub)
            if tick % 2 == 0:
                from app.workers.dgis_scrape_jobs import process_queued_scrape_jobs

                jobs = await process_queued_scrape_jobs()
                if jobs:
                    logger.info("dgis scrape jobs processed=%s", jobs)
        except Exception:
            logger.exception("scheduler iteration failed")
        await asyncio.sleep(interval_seconds)
