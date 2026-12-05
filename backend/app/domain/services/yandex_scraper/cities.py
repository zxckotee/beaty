"""Yandex Maps city catalog for admin scrape jobs."""

from __future__ import annotations

# yandex_region_id: numeric id in yandex.ru/maps/{id}/{slug}/...
# yandex_slug: path segment when it differs from admin slug (2GIS-style slug kept in UI).
CITY_CATALOG: list[dict[str, str]] = [
    {"slug": "moscow", "name": "Москва", "yandex_region_id": "213"},
    {"slug": "spb", "name": "Санкт-Петербург", "yandex_region_id": "2", "yandex_slug": "saint_petersburg"},
    {"slug": "novosibirsk", "name": "Новосибирск", "yandex_region_id": "65"},
    {"slug": "ekaterinburg", "name": "Екатеринбург", "yandex_region_id": "54"},
    {"slug": "kazan", "name": "Казань", "yandex_region_id": "43"},
    {
        "slug": "nizhniy_novgorod",
        "name": "Нижний Новгород",
        "yandex_region_id": "47",
        "yandex_slug": "nizhny_novgorod",
    },
    {"slug": "chelyabinsk", "name": "Челябинск", "yandex_region_id": "56"},
    {"slug": "krasnoyarsk", "name": "Красноярск", "yandex_region_id": "62"},
    {"slug": "samara", "name": "Самара", "yandex_region_id": "51"},
    {"slug": "ufa", "name": "Уфа", "yandex_region_id": "172"},
    {
        "slug": "rostov",
        "name": "Ростов-на-Дону",
        "yandex_region_id": "39",
        "yandex_slug": "rostov-na-donu",
    },
    {"slug": "krasnodar", "name": "Краснодар", "yandex_region_id": "35"},
    {"slug": "voronezh", "name": "Воронеж", "yandex_region_id": "36"},
    {"slug": "perm", "name": "Пермь", "yandex_region_id": "50"},
    {"slug": "volgograd", "name": "Волгоград", "yandex_region_id": "38"},
]

BEAUTY_QUERY_PRESETS: list[str] = [
    "салон красоты",
    "парикмахерская",
    "маникюр",
    "барбершоп",
    "косметология",
    "наращивание ресниц",
    "спа салон",
    "эпиляция",
]

_SLUG_INDEX: dict[str, dict[str, str]] = {c["slug"]: c for c in CITY_CATALOG}


def region_id_for_slug(city_slug: str) -> str | None:
    row = _SLUG_INDEX.get(city_slug)
    if not row:
        return None
    return row.get("yandex_region_id")


def yandex_city_slug(city_slug: str) -> str:
    row = _SLUG_INDEX.get(city_slug)
    if not row:
        return city_slug
    return row.get("yandex_slug") or city_slug