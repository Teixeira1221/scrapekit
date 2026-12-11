"""Turn an HTML page into records using a ScrapeSpec."""

from __future__ import annotations

import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Tag

from .spec import FieldSpec, ScrapeSpec

_NUM = re.compile(r"-?\d[\d.,\s]*")


def to_number(text: str, as_int: bool = False) -> float | int | None:
    match = _NUM.search(text or "")
    if not match:
        return None
    raw = re.sub(r"\s", "", match.group()).rstrip(".,")
    if "," in raw and "." in raw:
        dec = "." if raw.rfind(".") > raw.rfind(",") else ","
        raw = raw.replace("," if dec == "." else ".", "").replace(dec, ".")
    elif "," in raw:
        parts = raw.split(",")
        raw = raw.replace(",", "") if len(parts) > 2 or len(parts[-1]) == 3 else raw.replace(",", ".")
    try:
        value = float(raw)
    except ValueError:
        return None
    return int(value) if as_int else round(value, 2)


def _value(node: Tag, spec: FieldSpec, base_url: str):
    raw = node.get(spec.attr) if spec.attr else node.get_text(" ", strip=True)
    if isinstance(raw, list):  # e.g. class attribute
        raw = " ".join(raw)
    raw = (raw or "").strip()
    if spec.regex:
        match = re.search(spec.regex, raw)
        raw = (match.group(1) if match and match.groups() else match.group(0) if match else "").strip()
    if not raw:
        return None
    if spec.type == "url":
        return urljoin(base_url, raw)
    if spec.type in ("float", "price"):
        return to_number(raw)
    if spec.type == "int":
        return to_number(raw, as_int=True)
    return re.sub(r"\s+", " ", raw)


def extract_records(html: str, spec: ScrapeSpec, page_url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    records = []
    for item in soup.select(spec.item):
        record, keep = {}, True
        for f in spec.fields:
            nodes = item.select(f.css) if f.many else [n for n in [item.select_one(f.css)] if n is not None]
            values = [v for v in (_value(n, f, page_url) for n in nodes) if v is not None]
            value = values if f.many else (values[0] if values else None)
            if f.required and not value:
                keep = False
                break
            record[f.name] = value
        if keep:
            records.append(record)
    return records


def next_page_url(html: str, spec: ScrapeSpec, page_url: str) -> str | None:
    if not spec.next_page:
        return None
    node = BeautifulSoup(html, "lxml").select_one(spec.next_page)
    href = node.get("href") if node else None
    return urljoin(page_url, href) if href else None
