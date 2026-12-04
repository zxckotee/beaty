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