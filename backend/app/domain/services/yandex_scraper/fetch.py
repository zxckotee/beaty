"""HTTP fetch for Yandex Maps public pages."""

from __future__ import annotations

import asyncio
import logging

import httpx

logger = logging.getLogger(__name__)

_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


class MapsFetchError(Exception):
    def __init__(self, message: str, *, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


async def fetch_url(client: httpx.AsyncClient, url: str, *, retries: int = 2) -> str:
    last_exc: Exception | None = None
    for attempt in range(retries + 1):
        try:
            resp = await client.get(url, follow_redirects=True)
            if resp.status_code == 429:
                await asyncio.sleep(2.0 * (attempt + 1))
                last_exc = MapsFetchError("rate limited", status=429)
                continue
            if resp.status_code in (403, 503):
                raise MapsFetchError(f"HTTP {resp.status_code}", status=resp.status_code)
            resp.raise_for_status()
            return resp.text
        except httpx.HTTPError as exc:
            last_exc = exc
            await asyncio.sleep(1.0 * (attempt + 1))
    if isinstance(last_exc, MapsFetchError):
        raise last_exc
    raise MapsFetchError(str(last_exc or "fetch failed"))


def build_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(
        timeout=20.0,
        headers={"User-Agent": _USER_AGENT, "Accept-Language": "ru-RU,ru;q=0.9"},
    )