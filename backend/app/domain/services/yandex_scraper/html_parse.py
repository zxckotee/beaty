"""Parse organization ids and card fields from Yandex Maps HTML."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote, unquote

from app.domain.services.dgis_scraper.website import classify_website, extract_urls_from_html
from app.domain.services.yandex_scraper.cities import region_id_for_slug, yandex_city_slug

_ORG_URI = re.compile(r"ymapsbm1://org\?oid=(\d+)", re.IGNORECASE)
_ORG_URI_ENC = re.compile(r"oid%3D(\d+)", re.IGNORECASE)
_ORG_PATH = re.compile(r"/maps/org/[^/]+/(\d+)/?", re.IGNORECASE)
_PHONE = re.compile(r"tel:([+\d][\d\s\-()]{8,})")
_JSON_LD = re.compile(
    r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
    re.IGNORECASE | re.DOTALL,
)
_STATE_VIEW = re.compile(
    r'<script[^>]+type=["\']application/json["\'][^>]*class=["\']state-view["\'][^>]*>(.*?)</script>',
    re.IGNORECASE | re.DOTALL,
)
_CANONICAL = re.compile(
    r'<link[^>]+rel=["\']canonical["\'][^>]+href=["\']([^"\']+)["\']',
    re.IGNORECASE,
)
_CANONICAL_REV = re.compile(
    r'<link[^>]+href=["\']([^"\']+)["\'][^>]+rel=["\']canonical["\']',
    re.IGNORECASE,
)
_ITEMPROP_NAME = re.compile(
    r'itemprop=["\']name["\'][^>]*>([^<]+)<',
    re.IGNORECASE,
)
_H1_TITLE = re.compile(r'<h1[^>]*class="[^"]*card-title-view__title[^"]*"[^>]*>([^<]+)<', re.IGNORECASE)
_REVIEW_COUNT = re.compile(r"(\d[\d\s]*)\s+оцен", re.IGNORECASE)


@dataclass
class OrgCard:
    firm_id: str
    name: str
    phone: str | None
    address: str | None
    dgis_url: str
    rubrics: list[str]
    rating: float | None
    reviews_count: int | None
    has_own_website: bool
    website_url: str | None
    website_reason: str


def _append_oid(seen: set[str], order: list[str], oid: str) -> None:
    if not oid.isdigit() or len(oid) < 6:
        return
    if oid in seen:
        return
    seen.add(oid)
    order.append(oid)


def _walk_json_for_oids(node: Any, seen: set[str], order: list[str]) -> None:
    if isinstance(node, dict):
        for key, val in node.items():
            if key in ("oid", "orgId", "org_id") and isinstance(val, (str, int)):
                _append_oid(seen, order, str(val))
            elif isinstance(val, str) and "ymapsbm1://org?oid=" in val:
                for m in _ORG_URI.finditer(val):
                    _append_oid(seen, order, m.group(1))
            else:
                _walk_json_for_oids(val, seen, order)
    elif isinstance(node, list):
        for item in node:
            _walk_json_for_oids(item, seen, order)


def extract_org_ids_from_search_html(html: str) -> list[str]:
    seen: set[str] = set()
    order: list[str] = []
    for pattern in (_ORG_URI, _ORG_URI_ENC, _ORG_PATH):
        for m in pattern.finditer(html):
            _append_oid(seen, order, m.group(1))
    if not order:
        for m in _STATE_VIEW.finditer(html):
            raw = m.group(1).strip()
            try:
                data = json.loads(raw)
            except json.JSONDecodeError:
                continue
            _walk_json_for_oids(data, seen, order)
    return order


def search_url(city_slug: str, query: str, page: int = 1) -> str:
    region = region_id_for_slug(city_slug)
    if not region:
        raise ValueError(f"unknown city slug for Yandex Maps: {city_slug}")
    y_slug = yandex_city_slug(city_slug)
    q = quote(query)
    base = f"https://yandex.ru/maps/{region}/{y_slug}/search/{q}/"
    if page <= 1:
        return base
    return f"{base}?page={page}"


def search_url_for_query(city_slug: str, query: str, page: int = 1) -> str:
    return search_url(city_slug, query, page)


def org_page_url(org_id: str, html: str | None = None) -> str:
    if html:
        for pattern in (_CANONICAL, _CANONICAL_REV):
            m = pattern.search(html)
            if m:
                url = m.group(1).strip()
                if org_id in url and "/maps/org/" in url:
                    return url
    return f"https://yandex.ru/maps/org/-/{org_id}/"


def _normalize_phone(raw: str | None) -> str | None:
    if not raw:
        return None
    digits = re.sub(r"\D", "", raw)
    if len(digits) == 11 and digits.startswith("8"):
        digits = "7" + digits[1:]
    if len(digits) == 10:
        digits = "7" + digits
    if len(digits) < 10:
        return raw.strip() or None
    return "+" + digits if not raw.strip().startswith("+") else raw.strip()


def _parse_json_ld(html: str) -> dict[str, object] | None:
    for m in _JSON_LD.finditer(html):
        raw = m.group(1).strip()
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if isinstance(data, dict):
            return data
        if isinstance(data, list):
            for item in data:
                if isinstance(item, dict) and item.get("@type") in (
                    "LocalBusiness",
                    "HairSalon",
                    "BeautySalon",
                    "Organization",
                ):
                    return item
    return None


def _name_from_html(html: str, org_id: str) -> str:
    ld = _parse_json_ld(html)
    if ld and isinstance(ld.get("name"), str):
        return str(ld["name"]).strip()
    m = _ITEMPROP_NAME.search(html)
    if m:
        return unquote(m.group(1)).strip()
    h1 = _H1_TITLE.search(html)
    if h1:
        return unquote(h1.group(1)).strip()
    h1_any = re.search(r"<h1[^>]*>([^<]+)</h1>", html, re.IGNORECASE)
    if h1_any:
        return unquote(h1_any.group(1)).strip()
    return f"Организация {org_id}"


def _address_from_html(html: str) -> str | None:
    ld = _parse_json_ld(html)
    if ld:
        addr = ld.get("address")
        if isinstance(addr, str) and addr.strip():
            return addr.strip()
        if isinstance(addr, dict):
            parts = [addr.get("streetAddress"), addr.get("addressLocality")]
            text = ", ".join(p for p in parts if isinstance(p, str) and p.strip())
            if text:
                return text
    m = re.search(r'itemprop=["\']address["\'][^>]*content=["\']([^"\']+)', html, re.I)
    if m:
        return unquote(m.group(1)).strip()
    m2 = re.search(r'class="[^"]*business-contacts-view__address[^"]*"[^>]*>([^<]+)<', html, re.I)
    if m2:
        return m2.group(1).strip()
    return None


def _phone_from_html(html: str) -> str | None:
    ld = _parse_json_ld(html)
    if ld:
        tel = ld.get("telephone")
        if isinstance(tel, str):
            return _normalize_phone(tel)
        if isinstance(tel, list) and tel:
            return _normalize_phone(str(tel[0]))
    m = re.search(r'itemprop=["\']telephone["\'][^>]*>([^<]+)<', html, re.I)
    if m:
        return _normalize_phone(m.group(1))
    m2 = _PHONE.search(html)
    if m2:
        return _normalize_phone(m2.group(1))
    return None


def _rubrics_from_html(html: str) -> list[str]:
    rubrics: list[str] = []
    block = re.search(r'business-categories-view[^>]*>([\s\S]*?)</div>', html, re.I)
    if block:
        for m in re.finditer(r"<a[^>]*>([^<]+)</a>", block.group(1)):
            t = m.group(1).strip()
            if t and t not in rubrics:
                rubrics.append(t)
    if not rubrics:
        for m in re.finditer(r'"rubrics?"\s*:\s*\[([^\]]{0,2000})\]', html):
            chunk = m.group(1)
            for name in re.findall(r'"name"\s*:\s*"([^"]+)"', chunk):
                if name not in rubrics:
                    rubrics.append(name)
    return rubrics


def _parse_rating_text(text: str) -> float | None:
    t = text.strip().replace(",", ".")
    try:
        return float(t)
    except ValueError:
        return None


def _rating_from_html(html: str) -> tuple[float | None, int | None]:
    rating: float | None = None
    m = re.search(r'business-rating-badge-view__rating-text[^>]*>([^<]+)<', html, re.I)
    if m:
        rating = _parse_rating_text(m.group(1))
    if rating is None:
        ld = _parse_json_ld(html)
        if ld:
            agg = ld.get("aggregateRating")
            if isinstance(agg, dict) and agg.get("ratingValue") is not None:
                try:
                    rating = float(str(agg["ratingValue"]).replace(",", "."))
                except ValueError:
                    pass
    if rating is None:
        m2 = re.search(r'"rating"\s*:\s*([\d.,]+)', html)
        if m2:
            rating = _parse_rating_text(m2.group(1))

    reviews: int | None = None
    m3 = re.search(r"business-header-rating-view__text[^>]*>([^<]+)<", html, re.I)
    if m3:
        rm = _REVIEW_COUNT.search(m3.group(1))
        if rm:
            reviews = int(re.sub(r"\s", "", rm.group(1)))
    if reviews is None:
        m4 = re.search(r'"review(?:s)?_?count"\s*:\s*(\d+)', html, re.I)
        if m4:
            reviews = int(m4.group(1))
    return rating, reviews


def parse_org_html(html: str, *, city_slug: str, org_id: str) -> OrgCard:
    del city_slug  # reserved for future city-specific canonical URLs
    name = _name_from_html(html, org_id)
    address = _address_from_html(html)
    phone = _phone_from_html(html)
    rubrics = _rubrics_from_html(html)
    rating, reviews_count = _rating_from_html(html)
    urls = [
        u
        for u in extract_urls_from_html(html)
        if "yandex.ru/maps" not in u.lower() and "2gis." not in u.lower()
    ]
    itemprop_url = re.findall(
        r'itemprop=["\']url["\'][^>]*href=["\'](https?://[^"\']+)["\']',
        html,
        re.I,
    )
    for u in itemprop_url:
        low = u.lower()
        if "yandex.ru/maps" in low or "2gis." in low:
            continue
        if u not in urls:
            urls.append(u)
    wc = classify_website(urls)
    maps_url = org_page_url(org_id, html)
    return OrgCard(
        firm_id=org_id,
        name=name,
        phone=phone,
        address=address,
        dgis_url=maps_url,
        rubrics=rubrics,
        rating=rating,
        reviews_count=reviews_count,
        has_own_website=wc.has_own_website,
        website_url=wc.website_url,
        website_reason=wc.reason,
    )