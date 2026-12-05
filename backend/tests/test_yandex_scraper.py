from pathlib import Path

from app.domain.services.dgis_scraper.beauty import is_beauty_related
from app.domain.services.dgis_scraper.website import classify_website
from app.domain.services.yandex_scraper.html_parse import (
    extract_org_ids_from_search_html,
    parse_org_html,
    search_url_for_query,
)

_FIXTURES = Path(__file__).resolve().parent / "fixtures" / "yandex"


def test_search_url_for_query():
    u = search_url_for_query("krasnodar", "барбершоп")
    assert "yandex.ru/maps/35/krasnodar/search/" in u
    assert "%D0%B1" in u or "barber" in u.lower() or "\u0431" in u


def test_search_url_spb_yandex_slug():
    u = search_url_for_query("spb", "салон красоты")
    assert "/maps/2/saint_petersburg/search/" in u


def test_extract_org_ids_from_search():
    html = (_FIXTURES / "search_sample.html").read_text(encoding="utf-8")
    ids = extract_org_ids_from_search_html(html)
    assert "142493921821" in ids
    assert "111222333444" in ids
    assert "555666777888" in ids


def test_parse_org_html_sample():
    html = (_FIXTURES / "org_sample.html").read_text(encoding="utf-8")
    card = parse_org_html(html, city_slug="krasnodar", org_id="142493921821")
    assert card.name == "Студия красоты Лилия"
    assert card.phone is not None and "909" in card.phone
    assert "Красная" in (card.address or "")
    assert card.dgis_url.endswith("/142493921821/")
    assert card.has_own_website is False
    assert card.website_reason == "social_only"
    assert card.rating == 4.8
    assert card.reviews_count == 42
    assert is_beauty_related(card.rubrics, card.name)


def test_classify_own_site():
    wc = classify_website(["https://my-salon.ru/booking"])
    assert wc.has_own_website is True
    assert wc.reason == "own_site"


def test_classify_dikidi():
    wc = classify_website(["https://dikidi.net/12345"])
    assert wc.has_own_website is True
    assert wc.reason == "aggregator"


def test_classify_vk_only_not_own_site():
    wc = classify_website(["https://vk.ru/salon_example", "https://wa.me/79001234567"])
    assert wc.has_own_website is False
    assert wc.reason == "social_only"