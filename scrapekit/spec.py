"""A scrape job is described in YAML. This module loads and validates it.

Example::

    name: books
    start_url: https://books.toscrape.com/
    item: article.product_pod            # one element per record
    fields:
      title:  { css: h3 a, attr: title }
      price:  { css: .price_color, type: price }
      rating: { css: p.star-rating, attr: class, regex: "star-rating (\\w+)" }
      url:    { css: h3 a, attr: href, type: url }
    next_page: li.next a                 # optional pagination link
    max_pages: 5
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

FIELD_TYPES = {"text", "int", "float", "price", "url"}


class SpecError(ValueError):
    pass


@dataclass
class FieldSpec:
    name: str
    css: str
    attr: str | None = None  # read an attribute instead of the text
    regex: str | None = None  # keep the first capture group
    type: str = "text"
    many: bool = False  # collect every match into a list
    required: bool = False  # drop the record when this field is empty


@dataclass
class ScrapeSpec:
    name: str
    start_url: str
    item: str
    fields: list[FieldSpec]
    next_page: str | None = None
    max_pages: int = 1
    delay: float = 1.0  # seconds between requests
    respect_robots: bool = True
    headers: dict[str, str] = field(default_factory=dict)


def load_spec(path: str | Path) -> ScrapeSpec:
    path = Path(path)
    if not path.exists():
        raise SpecError(f"Spec file not found: {path}")
    return parse_spec(yaml.safe_load(path.read_text(encoding="utf-8")) or {})


def parse_spec(data: dict) -> ScrapeSpec:
    for key in ("name", "start_url", "item", "fields"):
        if not data.get(key):
            raise SpecError(f"Missing required key: '{key}'")
    if not str(data["start_url"]).startswith(("http://", "https://")):
        raise SpecError("start_url must start with http:// or https://")

    fields = []
    for name, raw in data["fields"].items():
        raw = {"css": raw} if isinstance(raw, str) else dict(raw or {})
        if not raw.get("css"):
            raise SpecError(f"Field '{name}' needs a 'css' selector")
        ftype = raw.get("type", "text")
        if ftype not in FIELD_TYPES:
            raise SpecError(f"Field '{name}' has unknown type '{ftype}' (use one of {sorted(FIELD_TYPES)})")
        if raw.get("regex"):
            try:
                re.compile(raw["regex"])
            except re.error as exc:
                raise SpecError(f"Field '{name}' has an invalid regex: {exc}") from exc
        fields.append(
            FieldSpec(
                name=name,
                css=raw["css"],
                attr=raw.get("attr"),
                regex=raw.get("regex"),
                type=ftype,
                many=bool(raw.get("many", False)),
                required=bool(raw.get("required", False)),
            )
        )

    return ScrapeSpec(
        name=str(data["name"]),
        start_url=str(data["start_url"]),
        item=str(data["item"]),
        fields=fields,
        next_page=data.get("next_page"),
        max_pages=max(1, int(data.get("max_pages", 1))),
        delay=float(data.get("delay", 1.0)),
        respect_robots=bool(data.get("respect_robots", True)),
        headers=dict(data.get("headers") or {}),
    )
