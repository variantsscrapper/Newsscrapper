"""Every site's latest headlines into one Excel workbook.

    uv run news-excel                       # output/news_<date>.xlsx
    uv run news-excel --site axios,ap --since 2026-12-13T00:00:00Z --out my.xlsx

Sheets: News (one row per headline, newest first) and Sites (count and errors per site).
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .read import Reader
from .sources import BY_KEY, SOURCES

ROOT = Path(__file__).resolve().parents[2]
HEAD, FILL = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="1F3864")


def _sheet(ws, headers, rows, widths, links=()):
    ws.append(headers)
    for c in ws[1]:
        c.font, c.fill = HEAD, FILL
    for r in rows:
        ws.append(r)
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.alignment = Alignment(vertical="top", wrap_text=len(str(c.value or "")) > 60)
        for i in links:
            if row[i].value and str(row[i].value).startswith("http"):
                row[i].hyperlink, row[i].style = row[i].value, "Hyperlink"
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions


def write(results, path: Path) -> Path:
    wb = Workbook()
    ws = wb.active
    ws.title = "News"
    rows = []
    for res in results:
        for it in res.items:
            pub = datetime.strptime(it.published, "%Y-%m-%dT%H:%M:%SZ") if it.published else None
            rows.append([res.name, it.title, pub, it.summary, it.author, it.link, it.image])
    rows.sort(key=lambda r: r[2] or datetime.min, reverse=True)
    _sheet(ws, ["Site", "Headline", "Published (UTC)", "Summary", "Author", "Link", "Image"], rows,
           [30, 70, 19, 80, 24, 60, 40], links=(5, 6))
    for row in ws.iter_rows(min_row=2):
        row[2].number_format = "yyyy-mm-dd hh:mm"

    ws2 = wb.create_sheet("Sites")
    _sheet(ws2, ["Site", "Key", "Read from", "Headlines", "Newest (UTC)", "Errors", "Feeds"],
           [[r.name, r.site, BY_KEY[r.site].kind, len(r.items),
             max((i.published for i in r.items if i.published), default=None),
             "\n".join(r.errors) or None, "\n".join(BY_KEY[r.site].urls)] for r in results],
           [32, 26, 14, 10, 21, 40, 70])
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    return path


def main() -> None:
    ap = argparse.ArgumentParser(prog="news-excel", description=__doc__.splitlines()[0])
    ap.add_argument("--site", help="comma-separated site keys (default: all)")
    ap.add_argument("--since", help="only headlines published after this UTC time, e.g. 2026-12-13T00:00:00Z")
    ap.add_argument("--out", help="Excel file (default output/news_<date>.xlsx)")
    a = ap.parse_args()
    keys = [k.strip().lower() for k in a.site.split(",")] if a.site else [s.key for s in SOURCES]
    bad = [k for k in keys if k not in BY_KEY]
    if bad:
        raise SystemExit(f"unknown site(s): {', '.join(bad)}; known: {', '.join(BY_KEY)}")
    results = Reader().get_many([BY_KEY[k] for k in keys])
    if a.since:
        cut = datetime.fromisoformat(a.since.replace("Z", "+00:00")).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        for r in results:
            r.items = [i for i in r.items if i.published and i.published > cut]
    now = datetime.now()
    out = Path(a.out) if a.out else ROOT / "output" / f"news_{now:%Y-%m-%d_%H%M}.xlsx"
    write(results, out)
    print(f"{sum(len(r.items) for r in results)} headlines from {len(results)} sites -> {out}")
    for r in results:
        print(f"  {len(r.items):4}  {r.name}" + (f"  ERRORS: {'; '.join(r.errors)}" if r.errors else ""))
