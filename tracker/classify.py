"""Clean, filter, tag and score news items."""
from __future__ import annotations

import html
import re
from datetime import datetime, timedelta, timezone

from .sources import Item

TAG_RE = re.compile(r"<[^>]+>")


def clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(TAG_RE.sub(" ", text or ""))).strip()


def split_source(title: str, source: str) -> tuple[str, str]:
    """Google News titles end with ' - Publisher'. Split that off."""
    if " - " in title:
        head, tail = title.rsplit(" - ", 1)
        if not source or tail.strip().lower() == source.strip().lower():
            return head.strip(), source or tail.strip()
    return title.strip(), source


def _contains(text: str, phrase: str) -> bool:
    return re.search(r"(?<![a-z0-9])" + re.escape(phrase.lower()) + r"(?![a-z0-9])", text) is not None


def _contains_exact(text: str, phrase: str) -> bool:
    return re.search(r"(?<![A-Za-z0-9])" + re.escape(phrase) + r"(?![A-Za-z0-9])", text) is not None


def detect_competitors(text: str, competitors: list[dict]) -> list[str]:
    """Names of watched companies mentioned in the text.

    Companies whose name is also an ordinary phrase (e.g. "Drone Defence")
    can set `case_sensitive: true` so only the capitalised name counts.
    """
    low = text.lower()
    found = []
    for c in competitors:
        aliases = c.get("aliases", [c["name"]])
        if c.get("case_sensitive"):
            hit = any(_contains_exact(text, a) for a in aliases)
        else:
            hit = any(_contains(low, a) for a in aliases)
        if hit:
            found.append(c["name"])
    return found


def keyword_hits(text: str, words: list[str]) -> int:
    low = text.lower()
    return sum(1 for w in words if _contains(low, w))


def process(items: list[Item], cfg: dict, now: datetime | None = None) -> list[Item]:
    """Return the items worth reporting, tagged and scored."""
    now = now or datetime.now(timezone.utc)
    cutoff = now - timedelta(hours=cfg.get("lookback_hours", 48))
    cats = cfg.get("categories", {})
    keywords = cfg.get("keywords", {})
    competitors = cfg.get("competitors", [])
    exclude = [w.lower() for w in cfg.get("exclude", [])]
    exclude_sources = [s.lower() for s in cfg.get("exclude_sources", [])]
    require_any = cfg.get("require_any", {})
    min_score = cfg.get("min_score", 3)

    kept: list[Item] = []
    for it in items:
        it.title, it.source = split_source(clean_text(it.title), it.source)
        it.summary = clean_text(it.summary)
        text = f"{it.title} {it.summary}"
        low = text.lower()

        if not it.title or any(w in low for w in exclude):
            continue
        if it.source and any(s in it.source.lower() for s in exclude_sources):
            continue
        # Topic sections can demand on-topic words (e.g. attacks must involve ships).
        needed = require_any.get(it.category)
        if needed and not it.competitor_hint and keyword_hits(text, needed) == 0:
            continue
        if it.published and it.published < cutoff:
            continue

        it.competitors = detect_competitors(text, competitors)
        # A company search only counts if the company is actually named.
        if it.competitor_hint and it.competitor_hint not in it.competitors:
            continue

        tags = {it.category}
        if it.competitors:
            comp_cats = {c.get("category", "competitor") for c in competitors if c["name"] in it.competitors}
            tags |= comp_cats
        for cat, words in keywords.items():
            if cat != it.category and keyword_hits(text, words) >= 2:
                tags.add(cat)

        hits = keyword_hits(text, keywords.get(it.category, []))
        if hits == 0 and not it.competitors:
            continue  # nothing relevant in the text

        score = cats.get(it.category, {}).get("weight", 1) + hits + 2 * len(it.competitors)
        if it.published and now - it.published <= timedelta(hours=24):
            score += 1
        it.tags = sorted(tags)
        it.score = float(score)
        if it.score >= min_score:
            kept.append(it)
    return kept
