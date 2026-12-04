"""Parse firm ids and card fields from 2GIS HTML (no Catalog API)."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from urllib.parse import quote, unquote

from app.domain.services.dgis_scraper.website import classify_website, extract_urls_from_html
from app.domain.services.dgis_scraper.cities import QUERY_RUBRIC_MAP, normalize_query_key
from app.domain.services.dgis_url import parse_dgis_url

_FIRM_HREF = re.compile(r"(?:/firm/|firm/)(\d{8,22})", re.IGNORECASE)
_PHONE = re.compile(r"tel:([+\d][\d\s\-()]{8,})")
_JSON_LD = re.compile(
    r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
    re.IGNORECASE | re.DOTALL,
)
_TITLE = re.compile(r"<title[^>]*>([^<]+)</title>", re.IGNORECASE)
_H1 = re.compile(r"<h1[^>]*>([^<]+)</h1>", re.IGNORECASE)


@dataclass
class FirmCard:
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


def extract_firm_ids_from_search_html(html: str) -> list[str]:
    seen: set[str] = set()
    order: list[str] = []
    for m in _FIRM_HREF.finditer(html):
        fid = m.group(1)
        if fid not in seen:
            seen.add(fid)
            order.append(fid)
    return order


def rubric_search_url(city_slug: str, latin_slug: str, rubric_id: str, page: int = 1) -> str:
    base = f"https://2gis.ru/{city_slug}/search/{latin_slug}/rubricId/{rubric_id}"
    if page <= 1:
        return base
    return f"{base}/page/{page}"


def search_url(city_slug: str, query: str, page: int = 1) -> str:
    q = quote(query)
    if page <= 1:
        return f"https://2gis.ru/{city_slug}/search/{q}"
    return f"https://2gis.ru/{city_slug}/search/{q}/page/{page}"


def search_url_for_query(city_slug: str, query: str, page: int = 1) -> str:
    """Prefer rubricId listing when preset is mapped (stable on server vs Cyrillic)."""
    mapped = QUERY_RUBRIC_MAP.get(normalize_query_key(query))
    if mapped:
        latin_slug, rubric_id = mapped
        return rubric_search_url(city_slug, latin_slug, rubric_id, page)
    return search_url(city_slug, query, page)


def firm_page_url(city_slug: str, firm_id: str) -> str:
    return f"https://2gis.ru/{city_slug}/firm/{firm_id}"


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


def _name_from_html(html: str, firm_id: str) -> str:
    ld = _parse_json_ld(html)
    if ld and isinstance(ld.get("name"), str):
        return str(ld["name"]).strip()
    h1 = _H1.search(html)
    if h1:
        return unquote(h1.group(1)).strip()
    title = _TITLE.search(html)
    if title:
        t = unquote(title.group(1)).strip()
        for sep in ("—", "–", "|", ","):
            if sep in t:
                t = t.split(sep)[0].strip()
        return t
    return f"Фирма {firm_id}"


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
    return None


def _phone_from_html(html: str) -> str | None:
    ld = _parse_json_ld(html)
    if ld:
        tel = ld.get("telephone")
        if isinstance(tel, str):
            return _normalize_phone(tel)
        if isinstance(tel, list) and tel:
            return _normalize_phone(str(tel[0]))
    m = _PHONE.search(html)
    if m:
        return _normalize_phone(m.group(1))
    m2 = re.search(r'"phone(?:s)?"\s*:\s*\[\s*"([^"]+)"', html)
    if m2:
        return _normalize_phone(m2.group(1))
    return None


def _rubrics_from_html(html: str) -> list[str]:
    rubrics: list[str] = []
    for m in re.finditer(r'"rubrics?"\s*:\s*\[([^\]]{0,2000})\]', html):
        chunk = m.group(1)
        for name in re.findall(r'"name"\s*:\s*"([^"]+)"', chunk):
            if name not in rubrics:
                rubrics.append(name)
    if not rubrics:
        for m in re.finditer(r'class="[^"]*rubric[^"]*"[^>]*>([^<]+)<', html, re.I):
            t = m.group(1).strip()
            if t and t not in rubrics:
                rubrics.append(t)
    return rubrics


def _rating_from_html(html: str) -> tuple[float | None, int | None]:
    m = re.search(r'"rating"\s*:\s*([\d.]+)', html)
    rating = float(m.group(1)) if m else None
    m2 = re.search(r'"review(?:s)?_?count"\s*:\s*(\d+)', html, re.I)
    reviews = int(m2.group(1)) if m2 else None
    return rating, reviews


def parse_firm_html(html: str, *, city_slug: str, firm_id: str) -> FirmCard:
    name = _name_from_html(html, firm_id)
    address = _address_from_html(html)
    phone = _phone_from_html(html)
    rubrics = _rubrics_from_html(html)
    rating, reviews_count = _rating_from_html(html)
    urls = extract_urls_from_html(html)
    wc = classify_website(urls)
    dgis_url = firm_page_url(city_slug, firm_id)
    parsed = parse_dgis_url(dgis_url)
    if parsed.dgis_url:
        dgis_url = parsed.dgis_url
    return FirmCard(
        firm_id=firm_id,
        name=name,
        phone=phone,
        address=address,
        dgis_url=dgis_url,
        rubrics=rubrics,
        rating=rating,
        reviews_count=reviews_count,
        has_own_website=wc.has_own_website,
        website_url=wc.website_url,
        website_reason=wc.reason,
    )