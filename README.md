# scrapekit

[![CI](https://github.com/Teixeira1221/scrapekit/actions/workflows/ci.yml/badge.svg)](https://github.com/Teixeira1221/scrapekit/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)
![License](https://img.shields.io/badge/license-MIT-green)

**Scrape any website into CSV, Excel or JSON by writing a short YAML file instead of code.**
It follows pagination, respects `robots.txt`, waits between requests and retries failed ones.

```yaml
# examples/books.yaml
name: books
start_url: https://books.toscrape.com/
item: article.product_pod            # one element = one row
fields:
  title:    { css: h3 a, attr: title, required: true }
  price:    { css: .price_color, type: price }
  rating:   { css: p.star-rating, attr: class, regex: "star-rating (\\w+)" }
  url:      { css: h3 a, attr: href, type: url }
next_page: li.next a
max_pages: 50
```

```
$ python -m scrapekit run examples/books.yaml -o output/books.xlsx
page 1: 20 records  https://books.toscrape.com/
page 2: 20 records  https://books.toscrape.com/catalogue/page-2.html
...
✓ 1000 records saved to output/books.xlsx
```

## Features

| | |
|---|---|
| **No code per site** | You describe each site in YAML with CSS selectors, attributes and regex |
| **Clean data** | Field types `text`, `int`, `float`, `price` (reads `1.299,90 €` and `£51.77`) and `url` (relative links become absolute) |
| **Lists** | `many: true` collects every match, for example all the tags of a post |
| **Pagination** | Follows the "next" link up to `max_pages` and stops if a page repeats |
| **Polite** | Checks `robots.txt`, waits `delay` seconds between requests and sends its own User-Agent |
| **Resilient** | Retries 429/5xx errors and network failures with exponential backoff and honours `Retry-After` |
| **Exports** | CSV (opens with accents in Excel), JSON, JSON Lines and **formatted Excel** with a bold header, frozen first row, filters and fitted column widths |
| **De-duplication** | `--dedupe FIELD` drops repeated rows |
| **Runs in the cloud** | A GitHub Actions workflow runs any spec and gives you the file to download |

## Quick start

```bash
git clone https://github.com/Teixeira1221/scrapekit.git
cd scrapekit
pip install -r requirements.txt

python -m scrapekit test examples/quotes.yaml                       # preview page 1
python -m scrapekit run  examples/quotes.yaml -o output/quotes.csv  # full run
python -m scrapekit run  examples/books.yaml  -o output/books.xlsx --pages 5 --dedupe title
```

`test` scrapes only the first page, shows the first records and warns about fields that are always empty. That usually means a selector is wrong.

## Field options

| Key | Meaning |
|---|---|
| `css` | CSS selector, relative to the `item` element (**required**) |
| `attr` | Read this attribute instead of the text (`href`, `src`, `title`, `class`) |
| `regex` | Keep the first capture group of this regular expression |
| `type` | `text` (default), `int`, `float`, `price`, `url` |
| `many` | `true` returns a list of every match |
| `required` | `true` drops the row when this field is empty |

Spec-level keys: `name`, `start_url`, `item`, `fields`, `next_page`, `max_pages` (default 1), `delay` (default 1 s), `respect_robots` (default true) and `headers`.

## Run it on GitHub Actions

Go to **Actions → Scrape → Run workflow**, choose a spec and a format, and download the result from the run's **Artifacts**.

## Examples included

- [`examples/books.yaml`](examples/books.yaml): 1,000 books with price, rating, stock and links
- [`examples/quotes.yaml`](examples/quotes.yaml): quotes with author and a list of tags
- [`examples/hacker-news.yaml`](examples/hacker-news.yaml): Hacker News front-page stories

## Project structure

```
scrapekit/
├── spec.py      # YAML spec loading and validation
├── extract.py   # HTML → records (types, regex, absolute URLs)
├── crawler.py   # pagination, robots.txt, delay, retries
├── export.py    # CSV / JSON / JSONL / Excel
└── cli.py       # `run` and `test` commands
tests/           # 25 tests with HTML fixtures and mocked HTTP
```

## Development

```bash
pip install -r requirements-dev.txt
pytest
ruff check .
```

## Responsible use

Only scrape data you are allowed to collect. Read the site's terms, keep the default delay and robots.txt checks on, and don't collect personal data without a legal basis (GDPR).

## License

MIT © Gabriel Teixeira
