"""Poll and run queued Yandex Maps scrape jobs (dgis_scrape_job table)."""

from __future__ import annotations

import logging
import uuid

from sqlalchemy import select

from app.core.db import SessionLocal
from app.domain.models import DgisScrapeJob
from app.domain.services.yandex_scraper.runner import run_scrape_job

logger = logging.getLogger(__name__)


async def process_queued_scrape_jobs() -> int:
    job_id: uuid.UUID | None = None
    async with SessionLocal() as session:
        job = await session.scalar(
            select(DgisScrapeJob)
            .where(DgisScrapeJob.status == "queued")
            .order_by(DgisScrapeJob.created_at)
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        if job is None:
            return 0
        job_id = job.id
        await session.commit()

    async with SessionLocal() as session:
        await run_scrape_job(session, job_id)
    logger.info("finished dgis scrape job %s", job_id)
    return 1