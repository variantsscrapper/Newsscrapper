"""The API.

    GET /news                        latest items from every site
    GET /news?site=axios,foxnews     only these sites (keys from /sites)
    GET /news?limit=10               at most 10 items per site (default 20)
    GET /news?since=2026-12-13T00:00:00Z   only items published after this time
    GET /news?refresh=true           skip the 10-minute cache
    GET /sites                       the sites and their keys
    GET /health
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from fastapi import FastAPI, HTTPException, Query

from .read import CACHE_S, Reader
from .sources import BY_KEY, SOURCES

app = FastAPI(title="News Feeds", version="0.1.0",
              description="Latest headlines from news sites' own public feeds: headline, link, time, "
                          "summary, author, image. No article text.")
reader = Reader()


def _since(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    try:
        d = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise HTTPException(400, "since must be an ISO 8601 time, e.g. 2026-12-13T00:00:00Z")
    d = d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    return d.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/sites")
def sites():
    return [{"site": s.key, "name": s.name, "home": s.home, "kind": s.kind, "feeds": list(s.urls)} for s in SOURCES]


@app.get("/news")
def news(site: Optional[str] = Query(None, description="comma-separated site keys; all when empty"),
         limit: int = Query(20, ge=1, le=200), since: Optional[str] = None, refresh: bool = False):
    keys = [k.strip().lower() for k in site.split(",") if k.strip()] if site else list(BY_KEY)
    unknown = [k for k in keys if k not in BY_KEY]
    if unknown:
        raise HTTPException(404, f"unknown site(s): {', '.join(unknown)}; see /sites")
    cutoff = _since(since)
    out = []
    for res in reader.get_many([BY_KEY[k] for k in keys], refresh):
        d = res.as_dict()
        if cutoff:
            d["items"] = [i for i in d["items"] if i["published"] and i["published"] > cutoff]
        d["count"] = len(d["items"])
        d["items"] = d["items"][:limit]
        out.append(d)
    return {"cache_seconds": CACHE_S, "sites": out}
