from pathlib import Path

from app.domain.services.dgis_scraper.beauty import is_beauty_related
from app.domain.services.dgis_scraper.html_parse import (
    extract_firm_ids_from_search_html,
    parse_firm_html,
    rubric_search_url,
    search_url_for_query,
)
from app.domain.services.dgis_scraper.website import classify_website

_FIXTURES = Path(__file__).resolve().parent / "fixtures" / "dgis"


def test_rubric_search_url():
    u = rubric_search_url("volgograd", "barbershopy", "110998")
    assert "/volgograd/search/barbershopy/rubricId/110998" in u
    u2 = search_url_for_query("volgograd", "барбершоп")
    assert "rubricId/110998" in u2


def test_extract_firm_ids_from_search():
    html = (_FIXTURES / "search_sample.html").read_text(encoding="utf-8")
    ids = extract_firm_ids_from_search_html(html)
    assert "141265770712989" in ids
    assert "70000001012345678" in ids


def test_parse_firm_html_sample():
    html = (_FIXTURES / "firm_sample.html").read_text(encoding="utf-8")
    card = parse_firm_html(html, city_slug="moscow", firm_id="141265770712989")
    assert card.name == "Студия красоты Лилия"
    assert card.phone is not None and "495" in card.phone
    assert "Примерная" in (card.address or "")
    assert card.has_own_website is False
    assert card.website_reason == "social_only"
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