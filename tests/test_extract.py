from pathlib import Path

import pytest

from scrapekit.extract import extract_records, next_page_url, to_number
from scrapekit.spec import SpecError, load_spec, parse_spec

ROOT = Path(__file__).resolve().parent.parent
FIX = Path(__file__).parent / "fixtures"
BASE = "https://books.toscrape.com/"


@pytest.fixture
def books_spec():
    return load_spec(ROOT / "examples" / "books.yaml")


def test_extract_books(books_spec):
    records = extract_records((FIX / "books_p1.html").read_text(), books_spec, BASE)
    assert len(records) == 2  # third item has no title and title is required
    first = records[0]
    assert first == {
        "title": "A Light in the Attic",
        "price": 51.77,
        "rating": "Three",
        "in_stock": "In stock",
        "url": "https://books.toscrape.com/catalogue/a-light_1000/index.html",
        "image": "https://books.toscrape.com/media/a.jpg",
    }
    assert records[1]["in_stock"] == "Out of stock"


def test_missing_optional_field_is_none(books_spec):
    records = extract_records((FIX / "books_p2.html").read_text(), books_spec, BASE + "catalogue/page-2.html")
    assert records[0]["image"] is None


def test_next_page(books_spec):
    html = (FIX / "books_p1.html").read_text()
    assert next_page_url(html, books_spec, BASE) == "https://books.toscrape.com/catalogue/page-2.html"
    assert next_page_url((FIX / "books_p2.html").read_text(), books_spec, BASE) is None


def test_many_field():
    spec = parse_spec(
        {"name": "q", "start_url": "https://x.example", "item": "div", "fields": {"tags": {"css": "a", "many": True}}}
    )
    records = extract_records("<div><a>python</a><a>web</a></div><div></div>", spec, "https://x.example")
    assert records == [{"tags": ["python", "web"]}, {"tags": []}]


@pytest.mark.parametrize(
    "text, expected", [("£51.77", 51.77), ("1.299,90 €", 1299.9), ("12,5", 12.5), ("3,500 reviews", 3500), ("none", None)]
)
def test_to_number(text, expected):
    assert to_number(text) == expected


def test_to_number_int():
    assert to_number("42.", as_int=True) == 42


@pytest.mark.parametrize(
    "data, message",
    [
        ({}, "Missing required key"),
        ({"name": "x", "start_url": "ftp://x", "item": "a", "fields": {"t": "a"}}, "start_url"),
        ({"name": "x", "start_url": "https://x", "item": "a", "fields": {"t": {"attr": "href"}}}, "needs a 'css'"),
        ({"name": "x", "start_url": "https://x", "item": "a", "fields": {"t": {"css": "a", "type": "date"}}}, "unknown type"),
        ({"name": "x", "start_url": "https://x", "item": "a", "fields": {"t": {"css": "a", "regex": "("}}}, "invalid regex"),
    ],
)
def test_invalid_specs(data, message):
    with pytest.raises(SpecError, match=message):
        parse_spec(data)


def test_all_example_specs_are_valid():
    for path in (ROOT / "examples").glob("*.yaml"):
        load_spec(path)
