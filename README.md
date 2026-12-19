# NewsFeeds

Latest headlines from a fixed list of news sites, as an HTTP API. Each site is read from
the public feed it publishes for programs: its RSS feed, or (AP and the Hearst papers, which
have no open RSS) its Google News sitemap. No browser, no LLM, no article text.

```
uv run news-feeds                 # http://127.0.0.1:8090  (interactive docs: /docs)
```

| Call | Returns |
|---|---|
| `GET /news` | every site, newest first, 20 items each |
| `GET /news?site=axios,foxnews` | only these sites (keys from `/sites`) |
| `GET /news?limit=50` | up to 50 items per site (max 200) |
| `GET /news?since=2026-12-13T00:00:00Z` | only items published after that time |
| `GET /news?refresh=true` | skip the cache |
| `GET /sites` | site keys, names, feeds |

Each item: `title, link, published (UTC), summary, author, image`. Sitemap sources (AP,
Hearst) carry no summary or author. Each site reports `count` and any `errors`.

Sites: ap, washingtonpost, foxnews, nbcnews, americanimmigrationcouncil, businessinsider,
axios, latimes, sfchronicle, houstonchronicle, timesunion -- feeds in `src/news_feeds/sources.py`.

Polite: each site is fetched at most once per 10 minutes however often the API is called;
if a fetch fails, the last good copy is served with the error attached.

Only headline, link, time and the feed's own summary are read -- never the article: several
sites are paywalled and the articles are the publishers' copyright. Link out to read them.

It listens on 127.0.0.1 (this machine) and has no login. Add an API key before exposing it.
