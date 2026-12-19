"""Latest news from a fixed list of news sites, as an HTTP API.

    uv run news-feeds                    # http://127.0.0.1:8090/news  (docs at /docs)
    uv run news-feeds --port 9000 --host 0.0.0.0
"""
from __future__ import annotations

import argparse


def main() -> None:
    ap = argparse.ArgumentParser(prog="news-feeds", description=__doc__.splitlines()[0])
    ap.add_argument("--host", default="127.0.0.1", help="127.0.0.1 = this machine only (default)")
    ap.add_argument("--port", type=int, default=8090)
    a = ap.parse_args()

    import uvicorn
    uvicorn.run("news_feeds.api:app", host=a.host, port=a.port)
