"""2GIS city slugs for admin scrape job multi-select."""

from __future__ import annotations

CITY_CATALOG: list[dict[str, str]] = [
    {"slug": "moscow", "name": "Москва"},
    {"slug": "spb", "name": "Санкт-Петербург"},
    {"slug": "novosibirsk", "name": "Новосибирск"},
    {"slug": "ekaterinburg", "name": "Екатеринбург"},
    {"slug": "kazan", "name": "Казань"},
    {"slug": "nizhniy_novgorod", "name": "Нижний Новгород"},
    {"slug": "chelyabinsk", "name": "Челябинск"},
    {"slug": "krasnoyarsk", "name": "Красноярск"},
    {"slug": "samara", "name": "Самара"},
    {"slug": "ufa", "name": "Уфа"},
    {"slug": "rostov", "name": "Ростов-на-Дону"},
    {"slug": "krasnodar", "name": "Краснодар"},
    {"slug": "voronezh", "name": "Воронеж"},
    {"slug": "perm", "name": "Пермь"},
    {"slug": "volgograd", "name": "Волгоград"},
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

# Канонические выдачи 2ГИС: /{city}/search/{latin}/rubricId/{id}
# Пример: .../volgograd/search/barbershopy/rubricId/110998/firm/70000001068708344/...
QUERY_RUBRIC_MAP: dict[str, tuple[str, str]] = {
    "барбершоп": ("barbershopy", "110998"),
    "маникюр": ("manikyur", "5603"),
    "педикюр": ("pedikyur", "5603"),
}


def normalize_query_key(query: str) -> str:
    return " ".join(str(query or "").strip().lower().split())