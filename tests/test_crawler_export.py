import csv
import json
from pathlib import Path

import httpx
import pytest
import respx
from openpyxl import load_workbook

from scrapekit.cli import main
from scrapekit.crawler import Crawler
from scrapekit.export import export
from scrapekit.spec import load_spec

ROOT = Path(__file__).resolve().parent.parent
FIX = Path(__file__).parent / "fixtures"


def mock_books(robots="User-agent: *\nAllow: /\n"):
    respx.get("https://books.toscrape.com/robots.txt").mock(return_value=httpx.Response(200, text=robots))
    respx.get("https://books.toscrape.com/").mock(return_value=httpx.Response(200, text=(FIX / "books_p1.html").read_text()))
    return respx.get("https://books.toscrape.com/catalogue/page-2.html").mock(
        return_value=httpx.Response(200, text=(FIX / "books_p2.html").read_text())
    )


def spec():
    s = load_spec(ROOT / "examples" / "books.yaml")
    s.delay = 0
    return s


@respx.mock
def test_crawl_follows_pagination_and_dedupes():
    mock_books()
    crawler = Crawler(spec(), sleep=lambda s: None)
    assert len(crawler.run()) == 4
    deduped = Crawler(spec(), sleep=lambda s: None).run(dedupe_on="title")
    assert [r["title"] for r in deduped] == ["A Light in the Attic", "Tipping the Velvet", "Soumission"]


@respx.mock
def test_robots_txt_is_respected():
    page2 = mock_books(robots="User-agent: *\nDisallow: /catalogue/\n")
    records = Crawler(spec(), sleep=lambda s: None).run()
    assert len(records) == 2
    assert not page2.called


@respx.mock
def test_retries_on_server_error():
    respx.get("https://books.toscrape.com/robots.txt").mock(return_value=httpx.Response(404))
    route = respx.get("https://books.toscrape.com/").mock(
        side_effect=[
            httpx.Response(503),
            httpx.Response(429, headers={"Retry-After": "1"}),
            httpx.Response(200, text=(FIX / "books_p2.html").read_text()),
        ]
    )
    waits = []
    s = spec()
    s.max_pages = 1
    records = Crawler(s, sleep=waits.append).run()
    assert len(records) == 2 and route.call_count == 3
    assert waits == [1, 1.0]


RECORDS = [{"title": "Café", "price": 9.5, "tags": ["a", "b"]}, {"title": "Tea", "extra": True}]


@pytest.mark.parametrize("ext", ["csv", "json", "jsonl", "xlsx"])
def test_export_formats(tmp_path, ext):
    path = export(RECORDS, tmp_path / f"out.{ext}")
    if ext == "csv":
        rows = list(csv.DictReader(path.open(encoding="utf-8-sig")))
        assert rows[0] == {"title": "Café", "price": "9.5", "tags": "a; b", "extra": ""}
    elif ext == "json":
        assert json.loads(path.read_text())[0]["tags"] == ["a", "b"]
    elif ext == "jsonl":
        assert len(path.read_text().splitlines()) == 2
    else:
        ws = load_workbook(path).active
        assert [c.value for c in ws[1]] == ["title", "price", "tags", "extra"]
        assert ws["A2"].value == "Café"


def test_export_unknown_format(tmp_path):
    with pytest.raises(ValueError):
        export(RECORDS, tmp_path / "out.pdf")


@respx.mock
def test_cli_run(tmp_path, monkeypatch):
    mock_books()
    monkeypatch.setattr("scrapekit.crawler.time.sleep", lambda s: None)
    out = tmp_path / "books.xlsx"
    assert main(["run", str(ROOT / "examples" / "books.yaml"), "-o", str(out), "--dedupe", "title"]) == 0
    assert load_workbook(out).active.max_row == 4
