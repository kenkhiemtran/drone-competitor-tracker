"""Build the list of searches and fetch news items from RSS feeds."""
from __future__ import annotations

import calendar
import math
import socket
import urllib.parse
from dataclasses import dataclass, field
from datetime import datetime, timezone

import feedparser

GOOGLE_NEWS = "https://news.google.com/rss/search?q={q}&hl=en-US&gl=US&ceid=US:en"
USER_AGENT = "LoricaCompetitorTracker/1.0 (+https://github.com)"
socket.setdefaulttimeout(20)


@dataclass
class Search:
    category: str
    label: str            # human-readable description of the search
    url: str
    competitor: str | None = None


@dataclass
class Item:
    title: str
    link: str
    source: str
    summary: str
    published: datetime | None
    category: str
    query: str
    competitor_hint: str | None = None
    tags: list[str] = field(default_factory=list)
    competitors: list[str] = field(default_factory=list)
    score: float = 0.0
    outlets: int = 1   # how many outlets carried this story


def google_news_url(query: str, lookback_hours: int) -> str:
    days = max(1, math.ceil(lookback_hours / 24))
    return GOOGLE_NEWS.format(q=urllib.parse.quote(f"{query} when:{days}d"))


def build_searches(cfg: dict) -> list[Search]:
    hours = cfg.get("lookback_hours", 48)
    searches: list[Search] = []
    for comp in cfg.get("competitors", []):
        searches.append(Search(
            category=comp.get("category", "competitor"),
            label=comp["name"],
            url=google_news_url(comp.get("query", f'"{comp["name"]}"'), hours),
            competitor=comp["name"],
        ))
    for category, queries in (cfg.get("topics") or {}).items():
        for q in queries:
            searches.append(Search(category=category, label=q, url=google_news_url(q, hours)))
    for feed in cfg.get("feeds") or []:
        searches.append(Search(category=feed.get("category", "competitor"),
                               label=feed["url"], url=feed["url"]))
    return searches


def _published(entry) -> datetime | None:
    parsed = entry.get("published_parsed") or entry.get("updated_parsed")
    if not parsed:
        return None
    return datetime.fromtimestamp(calendar.timegm(parsed), tz=timezone.utc)


def parse_feed(raw_or_url, search: Search) -> list[Item]:
    """Parse a feed (URL, file path or raw XML) into Items."""
    feed = feedparser.parse(raw_or_url, agent=USER_AGENT)
    items = []
    for e in feed.entries:
        source = ""
        if e.get("source") and isinstance(e.source, dict):
            source = e.source.get("title", "")
        items.append(Item(
            title=(e.get("title") or "").strip(),
            link=e.get("link", ""),
            source=source,
            summary=e.get("summary", ""),
            published=_published(e),
            category=search.category,
            query=search.label,
            competitor_hint=search.competitor,
        ))
    return items


def fetch_all(searches: list[Search], fixture: str | None = None) -> tuple[list[Item], list[str]]:
    """Fetch every search. Returns (items, errors).

    With `fixture`, every search reads the same local XML file instead of the
    internet. Used for offline tests.
    """
    items: list[Item] = []
    errors: list[str] = []
    for s in searches:
        try:
            feed_items = parse_feed(fixture or s.url, s)
            items.extend(feed_items)
        except Exception as exc:  # one bad feed must not stop the run
            errors.append(f"{s.label}: {exc}")
    return items, errors
