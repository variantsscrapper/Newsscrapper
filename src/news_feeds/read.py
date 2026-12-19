"""Reading a source: fetch its feeds, turn them into news items, cache the result.

Polite by construction: each source is fetched at most once per CACHE_S, however
often the API is called, and a feed that fails is reported, never retried in a loop.
"""
from __future__ import annotations

import html as H
import re
import threading
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Optional

import feedparser
from curl_cffi import requests

from .sources import Source

CACHE_S = 600
TIMEOUT_S = 25
SUMMARY_CHARS = 500


@dataclass
class Item:
    title: str
    link: str
    published: Optional[str]       # ISO 8601, UTC
    summary: Optional[str] = None
    author: Optional[str] = None
    image: Optional[str] = None


@dataclass
class SourceResult:
    site: str
    name: str
    fetched_at: str
    items: list[Item] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def as_dict(self, limit: Optional[int] = None) -> dict:
        d = asdict(self)
        d["count"] = len(self.items)
        if limit is not None:
            d["items"] = d["items"][:limit]
        return d


def _clean(text: Optional[str], limit: Optional[int] = None) -> Optional[str]:
    if not text:
        return None
    t = re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", text))).strip()
    if limit and len(t) > limit:
        t = t[:limit].rsplit(" ", 1)[0] + "…"
    return t or None


def _iso(value) -> Optional[str]:
    """Any feed date (RFC 822, ISO 8601, feedparser struct) -> ISO 8601 in UTC."""
    if not value:
        return None
    try:
        if isinstance(value, time.struct_time):
            d = datetime(*value[:6], tzinfo=timezone.utc)
        elif re.match(r"\d{4}-\d{2}-\d{2}", str(value)):
            d = datetime.fromisoformat(str(value).strip().replace("Z", "+00:00"))
        else:
            d = parsedate_to_datetime(str(value))
        if d.tzinfo is None:
            d = d.replace(tzinfo=timezone.utc)
        return d.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except Exception:  # noqa: BLE001
        return None


def parse_rss(text: str) -> list[Item]:
    out = []
    for e in feedparser.parse(text).entries:
        if not e.get("title") or not e.get("link"):
            continue
        image = None
        for m in (e.get("media_content") or []) + (e.get("media_thumbnail") or []):
            if m.get("url"):
                image = m["url"]
                break
        if not image:
            for enc in e.get("enclosures") or []:
                if str(enc.get("type", "")).startswith("image") and enc.get("href"):
                    image = enc["href"]
                    break
        out.append(Item(
            title=_clean(e.title) or e.title, link=e.link,
            published=_iso(e.get("published_parsed") or e.get("updated_parsed") or e.get("published")),
            summary=_clean(e.get("summary"), SUMMARY_CHARS), author=_clean(e.get("author")), image=image))
    return out


_NS = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9",
       "news": "http://www.google.com/schemas/sitemap-news/0.9",
       "image": "http://www.google.com/schemas/sitemap-image/1.1"}


def parse_news_sitemap(text: str) -> list[Item]:
    root = ET.fromstring(text.encode("utf-8") if isinstance(text, str) else text)
    out = []
    for u in root.findall("s:url", _NS):
        loc = u.findtext("s:loc", namespaces=_NS)
        title = u.findtext("news:news/news:title", namespaces=_NS)
        if not loc or not title:
            continue
        out.append(Item(
            title=_clean(title) or title, link=loc.strip(),
            published=_iso(u.findtext("news:news/news:publication_date", namespaces=_NS)
                           or u.findtext("s:lastmod", namespaces=_NS)),
            image=u.findtext("image:image/image:loc", namespaces=_NS)))
    return out


class Reader:
    def __init__(self):
        self._cache: dict[str, tuple[float, SourceResult]] = {}
        self._locks: dict[str, threading.Lock] = {}
        self._lock = threading.Lock()

    def _fetch(self, src: Source) -> SourceResult:
        res = SourceResult(src.key, src.name, datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
        seen: set[str] = set()
        with requests.Session(impersonate="chrome") as s:
            for url in src.urls:
                try:
                    r = s.get(url, timeout=TIMEOUT_S)
                    if r.status_code != 200:
                        res.errors.append(f"{url}: HTTP {r.status_code}")
                        continue
                    items = parse_rss(r.text) if src.kind == "rss" else parse_news_sitemap(r.text)
                except Exception as e:  # noqa: BLE001 -- reported per feed, never fatal
                    res.errors.append(f"{url}: {type(e).__name__}: {str(e)[:120]}")
                    continue
                for it in items:
                    key = it.link.split("?")[0].rstrip("/")
                    if key not in seen:          # the same story in two of a site's feeds
                        seen.add(key)
                        res.items.append(it)
        res.items.sort(key=lambda i: i.published or "", reverse=True)
        return res

    def get(self, src: Source, refresh: bool = False) -> SourceResult:
        with self._lock:
            lock = self._locks.setdefault(src.key, threading.Lock())
        with lock:                                # one fetch per source at a time
            hit = self._cache.get(src.key)
            if hit and not refresh and time.time() - hit[0] < CACHE_S:
                return hit[1]
            res = self._fetch(src)
            if res.items or not hit:
                self._cache[src.key] = (time.time(), res)
            else:                                 # failed now: keep serving the last good copy
                hit[1].errors = res.errors
                return hit[1]
            return res

    def get_many(self, sources: list[Source], refresh: bool = False) -> list[SourceResult]:
        with ThreadPoolExecutor(max_workers=6) as pool:   # different sites: in parallel
            return list(pool.map(lambda s: self.get(s, refresh), sources))
