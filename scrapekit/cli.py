"""scrapekit command line.

python -m scrapekit run examples/books.yaml -o output/books.xlsx
python -m scrapekit run examples/quotes.yaml -o output/quotes.csv --pages 3
python -m scrapekit test examples/books.yaml      # scrape page 1 and preview
"""

from __future__ import annotations

import argparse
import json
import logging
import sys

import httpx

from . import __version__
from .crawler import Crawler
from .export import FORMATS, export
from .spec import SpecError, load_spec

log = logging.getLogger("scrapekit")


def cmd_run(args) -> int:
    spec = load_spec(args.spec)
    if args.pages:
        spec.max_pages = args.pages
    records = Crawler(spec).run(dedupe_on=args.dedupe)
    if not records:
        log.error("No records found. Check the 'item' selector with `scrapekit test`.")
        return 1
    path = export(records, args.output or f"output/{spec.name}.csv", args.format)
    log.info("✓ %d records saved to %s", len(records), path)
    return 0


def cmd_test(args) -> int:
    spec = load_spec(args.spec)
    spec.max_pages = 1
    records = Crawler(spec).run()
    print(f"{len(records)} records on the first page. First {min(3, len(records))}:")
    print(json.dumps(records[:3], ensure_ascii=False, indent=2))
    empty = [f.name for f in spec.fields if records and all(r.get(f.name) in (None, []) for r in records)]
    if empty:
        print(f"⚠ These fields were always empty: {', '.join(empty)}")
    return 0 if records else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="scrapekit", description="Config-driven web scraping to CSV, Excel and JSON.")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_run = sub.add_parser("run", help="Scrape and export")
    p_run.add_argument("spec", help="YAML spec file")
    p_run.add_argument("-o", "--output", help="Output file (format from extension)")
    p_run.add_argument("-f", "--format", choices=FORMATS)
    p_run.add_argument("--pages", type=int, help="Override max_pages")
    p_run.add_argument("--dedupe", metavar="FIELD", help="Drop records with a repeated value in FIELD")
    p_run.set_defaults(func=cmd_run)

    p_test = sub.add_parser("test", help="Scrape the first page and preview the records")
    p_test.add_argument("spec")
    p_test.set_defaults(func=cmd_test)

    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    try:
        return args.func(args)
    except SpecError as exc:
        log.error("Spec error: %s", exc)
        return 2
    except httpx.HTTPError as exc:
        log.error("Request failed: %s", exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
