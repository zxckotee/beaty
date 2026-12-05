"""Execute a dgis_scrape_job via Yandex Maps HTML (worker entry)."""

from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.models import DgisScrapeJob
from app.domain.services.dgis_lead_service import LeadUpsertPayload, upsert_lead
from app.domain.services.dgis_scraper.beauty import is_beauty_related
from app.domain.services.yandex_scraper.cities import region_id_for_slug
from app.domain.services.yandex_scraper.fetch import MapsFetchError, build_client, fetch_url
from app.domain.services.yandex_scraper.html_parse import (
    extract_org_ids_from_search_html,
    org_page_url,
    parse_org_html,
    search_url_for_query,
)

logger = logging.getLogger(__name__)


async def run_scrape_job(session: AsyncSession, job_id: uuid.UUID) -> None:
    job = await session.get(DgisScrapeJob, job_id)
    if job is None or job.status in ("completed", "cancelled"):
        return

    if job.status == "queued":
        job.status = "running"
        job.started_at = datetime.now(UTC)
        job.error_message = None
        await session.commit()

    cities = [str(c) for c in (job.city_slugs or []) if c]
    queries = [str(q) for q in (job.queries or []) if q]
    delay_sec = max(job.delay_ms, 300) / 1000.0
    max_pages = max(1, min(job.max_pages_per_query, 10))

    try:
        async with build_client() as client:
            for city in cities:
                if region_id_for_slug(city) is None:
                    job.errors += 1
                    logger.warning("unknown city slug for Yandex Maps: %s", city)
                    continue
                if await _job_cancelled(session, job_id):
                    return
                for query in queries:
                    if await _job_cancelled(session, job_id):
                        return
                    org_ids: list[str] = []
                    for page in range(1, max_pages + 1):
                        url = search_url_for_query(city, query, page)
                        try:
                            html = await fetch_url(client, url)
                        except MapsFetchError as exc:
                            job.errors += 1
                            if exc.status in (403, 429):
                                raise
                            logger.warning("search fetch failed %s: %s", url, exc)
                            break
                        page_ids = extract_org_ids_from_search_html(html)
                        if not page_ids:
                            break
                        org_ids.extend(page_ids)
                        await asyncio.sleep(delay_sec)

                    seen: set[str] = set()
                    for org_id in org_ids:
                        if org_id in seen:
                            continue
                        seen.add(org_id)
                        if await _job_cancelled(session, job_id):
                            return
                        job.firms_seen += 1
                        f_url = org_page_url(org_id)
                        try:
                            html = await fetch_url(client, f_url)
                        except MapsFetchError:
                            job.errors += 1
                            await session.commit()
                            await asyncio.sleep(delay_sec)
                            continue

                        card = parse_org_html(html, city_slug=city, org_id=org_id)
                        if not is_beauty_related(card.rubrics, card.name):
                            await session.commit()
                            await asyncio.sleep(delay_sec)
                            continue

                        if card.has_own_website:
                            job.skipped_has_site += 1
                            await session.commit()
                            await asyncio.sleep(delay_sec)
                            continue

                        payload = LeadUpsertPayload(
                            firm_id=card.firm_id,
                            name=card.name,
                            phone=card.phone,
                            address=card.address,
                            dgis_url=card.dgis_url,
                            city_slug=city,
                            rubrics=card.rubrics,
                            rating=card.rating,
                            reviews_count=card.reviews_count,
                            has_own_website=card.has_own_website,
                            website_url=card.website_url,
                            website_reason=card.website_reason,
                        )
                        lead, created = await upsert_lead(
                            session, payload, job_id=job_id, only_without_site=True
                        )
                        if lead and created:
                            job.leads_saved += 1
                        await session.commit()
                        await asyncio.sleep(delay_sec)

        job = await session.get(DgisScrapeJob, job_id)
        if job and job.status != "cancelled":
            job.status = "completed"
            job.finished_at = datetime.now(UTC)
            if job.firms_seen == 0 and not job.error_message:
                job.error_message = (
                    "Карточки в выдаче не найдены: Яндекс Карты не отдали HTML с организациями "
                    "(блокировка IP, капча или недоступность с сервера). "
                    "Проверьте egress воркера на yandex.ru/maps и повторите с большей паузой."
                )
            elif job.firms_seen > 0 and job.leads_saved == 0 and not job.error_message:
                job.error_message = (
                    f"Обработано карточек: {job.firms_seen}. "
                    f"Без сайта не найдено (пропущено с сайтом/агрегатором: {job.skipped_has_site}). "
                    "Это нормально, если в городе мало целевых ICP."
                )
            await session.commit()
    except Exception as exc:
        logger.exception("scrape job %s failed", job_id)
        job = await session.get(DgisScrapeJob, job_id)
        if job:
            job.status = "failed"
            job.finished_at = datetime.now(UTC)
            job.error_message = str(exc)[:2000]
            await session.commit()


async def _job_cancelled(session: AsyncSession, job_id: uuid.UUID) -> bool:
    status = await session.scalar(select(DgisScrapeJob.status).where(DgisScrapeJob.id == job_id))
    return status == "cancelled"