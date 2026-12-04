"""Dashboard aggregates for platform admin."""

from __future__ import annotations

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.models import DgisLead, DgisScrapeJob, Tenant


async def get_admin_dashboard_stats(session: AsyncSession) -> dict[str, Any]:
    leads_total = int(await session.scalar(select(func.count()).select_from(DgisLead)) or 0)
    leads_no_site = int(
        await session.scalar(
            select(func.count()).select_from(DgisLead).where(DgisLead.has_own_website.is_(False))
        )
        or 0
    )
    leads_new = int(
        await session.scalar(
            select(func.count()).select_from(DgisLead).where(DgisLead.pipeline_status == "new")
        )
        or 0
    )
    tenants_total = int(await session.scalar(select(func.count()).select_from(Tenant)) or 0)

    jobs_queued = int(
        await session.scalar(
            select(func.count()).select_from(DgisScrapeJob).where(DgisScrapeJob.status == "queued")
        )
        or 0
    )
    jobs_running = int(
        await session.scalar(
            select(func.count()).select_from(DgisScrapeJob).where(DgisScrapeJob.status == "running")
        )
        or 0
    )

    last_job = await session.scalar(
        select(DgisScrapeJob).order_by(DgisScrapeJob.created_at.desc()).limit(1)
    )
    last_job_summary: dict[str, Any] | None = None
    if last_job:
        last_job_summary = {
            "id": str(last_job.id),
            "status": last_job.status,
            "firms_seen": last_job.firms_seen,
            "leads_saved": last_job.leads_saved,
            "skipped_has_site": last_job.skipped_has_site,
            "errors": last_job.errors,
            "error_message": last_job.error_message,
            "finished_at": last_job.finished_at.isoformat() if last_job.finished_at else None,
        }

    return {
        "leads_total": leads_total,
        "leads_no_site": leads_no_site,
        "leads_new": leads_new,
        "tenants_total": tenants_total,
        "jobs_queued": jobs_queued,
        "jobs_running": jobs_running,
        "last_job": last_job_summary,
    }


async def probe_dgis_search() -> dict[str, Any]:
    """Quick live check that worker host can read 2GIS search HTML."""
    from app.domain.services.dgis_scraper.fetch import build_client, fetch_url
    from app.domain.services.dgis_scraper.html_parse import (
        extract_firm_ids_from_search_html,
        rubric_search_url,
        search_url_for_query,
    )

    # Сначала rubricId (как в браузере), затем текстовый запрос — что сработает на сервере.
    probe_urls = [
        rubric_search_url("volgograd", "barbershopy", "110998"),
        search_url_for_query("krasnodar", "барбершоп"),
        search_url_for_query("krasnodar", "салон красоты"),
    ]
    url = probe_urls[0]
    errors: list[str] = []
    try:
        async with build_client() as client:
            for candidate in probe_urls:
                url = candidate
                html = await fetch_url(client, url)
                ids = extract_firm_ids_from_search_html(html)
                if ids:
                    return {
                        "ok": True,
                        "firm_ids_sample": len(ids),
                        "html_bytes": len(html),
                        "probe_url": url,
                    }
                errors.append(f"{url}: 0 карточек ({len(html)} байт)")
        return {
            "ok": False,
            "error": "; ".join(errors)[:500] or "пустая выдача",
            "probe_url": probe_urls[-1],
        }
    except Exception as exc:
        return {"ok": False, "error": str(exc)[:500], "probe_url": url}