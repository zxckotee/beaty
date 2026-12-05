"""Yandex Maps HTML scraping for platform lead generation (admin)."""

from app.domain.services.yandex_scraper.runner import run_scrape_job

__all__ = ["run_scrape_job"]