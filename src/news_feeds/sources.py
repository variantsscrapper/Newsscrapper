"""The news sites, and the public feed each publishes for programs (checked 2026-12-13).

    rss           the site's own RSS/Atom feed(s)
    news-sitemap  the site's Google News sitemap -- the list of fresh articles it
                  publishes for search engines (headline, link, time; no summary).
                  Used where the site offers no open RSS feed.

Only headline, link, time, the feed's own summary, author and image are read --
never the article itself (several of these sites are paywalled, and the articles
are the publishers' copyright).
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Source:
    key: str          # used in the API: /news?site=<key>
    name: str
    home: str
    kind: str         # "rss" | "news-sitemap"
    urls: tuple[str, ...]


SOURCES: list[Source] = [
    # AP's RSS answers 401; its news sitemap is open.
    Source("ap", "Associated Press", "https://apnews.com/", "news-sitemap",
           ("https://apnews.com/news-sitemap-content.xml",)),
    Source("washingtonpost", "The Washington Post", "https://www.washingtonpost.com/", "rss",
           ("https://feeds.washingtonpost.com/rss/national", "https://feeds.washingtonpost.com/rss/politics",
            "https://feeds.washingtonpost.com/rss/world")),
    Source("foxnews", "Fox News", "https://www.foxnews.com/", "rss",
           ("https://moxie.foxnews.com/google-publisher/latest.xml",)),
    Source("nbcnews", "NBC News", "https://www.nbcnews.com/", "rss",
           ("https://feeds.nbcnews.com/nbcnews/public/news",)),
    Source("americanimmigrationcouncil", "American Immigration Council",
           "https://www.americanimmigrationcouncil.org/", "rss",
           ("https://www.americanimmigrationcouncil.org/feed/",)),
    Source("businessinsider", "Business Insider", "https://www.businessinsider.com/", "rss",
           ("https://feeds.businessinsider.com/custom/all",)),
    Source("axios", "Axios", "https://www.axios.com/", "rss", ("https://api.axios.com/feed/",)),
    Source("latimes", "Los Angeles Times", "https://www.latimes.com/", "rss", ("https://www.latimes.com/index.rss",)),
    # Hearst papers: no open RSS; each news sitemap has the paper's own stories
    # (local.xml) and the AP wire (ap.xml) -- only local.xml is read, AP is above.
    Source("sfchronicle", "San Francisco Chronicle (Hearst)", "https://www.sfchronicle.com/", "news-sitemap",
           ("https://www.sfchronicle.com/sitemap/news/local.xml",)),
    Source("houstonchronicle", "Houston Chronicle (Hearst)", "https://www.houstonchronicle.com/", "news-sitemap",
           ("https://www.houstonchronicle.com/sitemap/news/local.xml",)),
    Source("timesunion", "Times Union (Hearst)", "https://www.timesunion.com/", "news-sitemap",
           ("https://www.timesunion.com/sitemap/news/local.xml",)),
]

BY_KEY = {s.key: s for s in SOURCES}
