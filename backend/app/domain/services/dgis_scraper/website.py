"""Classify whether a firm has its own website (ICP filter)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import urlparse

_SOCIAL = (
    "instagram.com",
    "instagr.am",
    "vk.com",
    "vk.ru",
    "vk.me",
    "t.me",
    "telegram.me",
    "wa.me",
    "whatsapp.com",
    "facebook.com",
    "fb.com",
    "ok.ru",
    "youtube.com",
    "youtu.be",
    "tiktok.com",
)
_AGGREGATORS = (
    "dikidi.net",
    "dikidi.app",
    "yclients.com",
    "altegio.ru",
    "alteg.io",
    "sonline.su",
    "zoon.ru",
    "yandex.ru/maps",
    "2gis.",
    "link.2gis",
    "go.2gis",
)
_SKIP_SCHEMES = ("tel:", "mailto:", "javascript:")
_IGNORE_HOSTS = (
    "otello.ru",
    "help.2gis.com",
    "help.2gis.ru",
    "redirect.2gis.com",
    "account.2gis.com",
)


@dataclass(frozen=True)
class WebsiteClassification:
    has_own_website: bool
    website_url: str | None
    reason: str  # empty | social_only | aggregator | own_site | 2gis_only


_URL_RE = re.compile(r"""href=["'](https?://[^"'>\s]+)["']""", re.IGNORECASE)


def _host(url: str) -> str:
    try:
        return (urlparse(url).netloc or "").lower().replace("www.", "")
    except Exception:
        return ""


def _is_social(host: str) -> bool:
    return any(host == d or host.endswith("." + d) for d in _SOCIAL)


def _is_aggregator(host: str, url: str) -> bool:
    low = url.lower()
    if any(frag in low for frag in _AGGREGATORS):
        return True
    return any(host == d or host.endswith("." + d) for d in _AGGREGATORS if not d.endswith("."))


def extract_urls_from_html(html: str) -> list[str]:
    urls: list[str] = []
    for m in _URL_RE.finditer(html):
        u = m.group(1).strip()
        if u.lower().startswith(_SKIP_SCHEMES):
            continue
        urls.append(u)
    return urls


def classify_website(urls: list[str]) -> WebsiteClassification:
    external: list[str] = []
    for u in urls:
        host = _host(u)
        if not host or "2gis." in host:
            continue
        if any(host == h or host.endswith("." + h) for h in _IGNORE_HOSTS):
            continue
        external.append(u)

    if not external:
        return WebsiteClassification(False, None, "empty")

    own: list[str] = []
    social_only = True
    for u in external:
        host = _host(u)
        if _is_aggregator(host, u):
            return WebsiteClassification(True, u, "aggregator")
        if _is_social(host):
            continue
        social_only = False
        own.append(u)

    if own:
        return WebsiteClassification(True, own[0], "own_site")
    if social_only:
        return WebsiteClassification(False, external[0], "social_only")
    return WebsiteClassification(False, None, "empty")