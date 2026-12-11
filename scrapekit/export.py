"""Write records to CSV, JSON, JSON Lines or Excel."""

from __future__ import annotations

import csv
import json
from pathlib import Path

FORMATS = ("csv", "json", "jsonl", "xlsx")


def _columns(records: list[dict]) -> list[str]:
    cols: list[str] = []
    for r in records:
        cols.extend(k for k in r if k not in cols)
    return cols


def _flat(value):
    return "; ".join(map(str, value)) if isinstance(value, list) else value


def export(records: list[dict], path: str | Path, fmt: str | None = None) -> Path:
    path = Path(path)
    fmt = (fmt or path.suffix.lstrip(".")).lower()
    if fmt not in FORMATS:
        raise ValueError(f"Unknown format '{fmt}'. Use one of: {', '.join(FORMATS)}")
    path.parent.mkdir(parents=True, exist_ok=True)
    cols = _columns(records)

    if fmt == "csv":
        with open(path, "w", newline="", encoding="utf-8-sig") as fh:  # BOM so Excel reads accents
            writer = csv.DictWriter(fh, fieldnames=cols)
            writer.writeheader()
            writer.writerows({k: _flat(r.get(k)) for k in cols} for r in records)
    elif fmt == "json":
        path.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
    elif fmt == "jsonl":
        path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf-8")
    else:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill
        from openpyxl.utils import get_column_letter

        wb = Workbook()
        ws = wb.active
        ws.title = "data"
        ws.append(cols)
        for cell in ws[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="1F2937")
        for r in records:
            ws.append([_flat(r.get(k)) for k in cols])
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
        for i, col in enumerate(cols, start=1):
            longest = max([len(str(col))] + [len(str(_flat(r.get(col)) or "")) for r in records[:500]])
            ws.column_dimensions[get_column_letter(i)].width = min(60, longest + 2)
        wb.save(path)
    return path
