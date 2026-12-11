"""Fetch pages politely: robots.txt, a delay between requests, retries with backoff."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable, Iterator
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx

from .extract import extract_records, next_page_url
from .spec import ScrapeSpec

log = logging.getLogger(__name__)
USER_AGENT = "scrapekit/1.0 (+https://github.com/Teixeira1221/scrapekit)"
RETRY_STATUSES = {429, 500, 502, 503, 504}


class Crawler:
    def __init__(
        self, spec: ScrapeSpec, client: httpx.Client | None = None, sleep: Callable[[float], None] = time.sleep, retries: int = 3
    ):
        self.spec = spec
        headers = {"User-Agent": USER_AGENT, **spec.headers}
        self.client = client or httpx.Client(headers=headers, timeout=30, follow_redirects=True)
        self.sleep = sleep
        self.retries = retries
        self._robots: dict[str, RobotFileParser | None] = {}
        self._last_request = 0.0

    # robots.txt -------------------------------------------------------------
    def allowed(self, url: str) -> bool:
        if not self.spec.respect_robots:
            return True
        parts = urlparse(url)
        root = f"{parts.scheme}://{parts.netloc}"
        if root not in self._robots:
            parser = RobotFileParser()
            try:
                resp = self.client.get(f"{root}/robots.txt")
                parser.parse(resp.text.splitlines() if resp.status_code == 200 else [])
            except httpx.HTTPError:
                parser.parse([])
            self._robots[root] = parser
        return self._robots[root].can_fetch(USER_AGENT, url)

    # fetching ---------------------------------------------------------------
    def fetch(self, url: str) -> str:
        wait = self.spec.delay - (time.monotonic() - self._last_request)
        if self._last_request and wait > 0:
            self.sleep(wait)
        for attempt in range(self.retries + 1):
            self._last_request = time.monotonic()
            try:
                resp = self.client.get(url)
                if resp.status_code in RETRY_STATUSES and attempt < self.retries:
                    retry_after = resp.headers.get("Retry-After", "")
                    backoff = float(retry_after) if retry_after.isdigit() else 2**attempt
                    log.warning("HTTP %s on %s, retrying in %.0fs", resp.status_code, url, backoff)
                    self.sleep(backoff)
                    continue
                resp.raise_for_status()
                return resp.text
            except httpx.TransportError as exc:
                if attempt == self.retries:
                    raise
                log.warning("%s on %s, retrying", type(exc).__name__, url)
                self.sleep(2**attempt)
        raise RuntimeError("unreachable")

    # crawling ---------------------------------------------------------------
    def pages(self) -> Iterator[tuple[str, list[dict]]]:
        url, seen = self.spec.start_url, set()
        for page in range(1, self.spec.max_pages + 1):
            if not url or url in seen:
                break
            if not self.allowed(url):
                log.warning("robots.txt disallows %s — stopping", url)
                break
            seen.add(url)
            html = self.fetch(url)
            records = extract_records(html, self.spec, url)
            log.info("page %d: %d records  %s", page, len(records), url)
            yield url, records
            url = next_page_url(html, self.spec, url)

    def run(self, dedupe_on: str | None = None) -> list[dict]:
        out, keys = [], set()
        for _, records in self.pages():
            for r in records:
                if dedupe_on:
                    key = r.get(dedupe_on)
                    if key in keys:
                        continue
                    keys.add(key)
                out.append(r)
        return out
