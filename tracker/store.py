"""Keep a running history (CSV) and remove duplicates."""
from __future__ import annotations

import csv
import hashlib
import re
from datetime import datetime, timedelta, timezone
from difflib import SequenceMatcher
from pathlib import Path

from .sources import Item

FIELDS = ["id", "first_seen", "published", "category", "tags", "competitors",
          "score", "title", "source", "link", "query"]


def title_key(title: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", title.lower()).strip()


def item_id(title: str) -> str:
    return hashlib.sha1(title_key(title).encode()).hexdigest()[:12]


def load_history(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def dedupe(items: list[Item], history: list[dict], now: datetime,
           similarity: float = 0.88, window_days: int = 7) -> list[Item]:
    """Drop items already seen (same or near-identical headline)."""
    seen_ids = {r["id"] for r in history}
    recent = [title_key(r["title"]) for r in history
              if r.get("first_seen", "") >= (now - timedelta(days=window_days)).date().isoformat()]
    unique: list[Item] = []
    for it in sorted(items, key=lambda x: -x.score):
        key = title_key(it.title)
        if item_id(it.title) in seen_ids:
            continue
        if any(SequenceMatcher(None, key, r).ratio() >= similarity for r in recent):
            continue
        seen_ids.add(item_id(it.title))
        recent.append(key)
        unique.append(it)
    return unique


def append_history(path: Path, items: list[Item], now: datetime) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    new_file = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new_file:
            w.writeheader()
        for it in items:
            w.writerow({
                "id": item_id(it.title),
                "first_seen": now.date().isoformat(),
                "published": it.published.isoformat() if it.published else "",
                "category": it.category,
                "tags": ";".join(it.tags),
                "competitors": ";".join(it.competitors),
                "score": f"{it.score:g}",
                "title": it.title,
                "source": it.source,
                "link": it.link,
                "query": it.query,
            })


def competitor_counts(history: list[dict], now: datetime, days: int = 30) -> dict[str, int]:
    since = (now - timedelta(days=days)).date().isoformat()
    counts: dict[str, int] = {}
    for r in history:
        if r.get("first_seen", "") < since:
            continue
        for c in filter(None, r.get("competitors", "").split(";")):
            counts[c] = counts.get(c, 0) + 1
    return dict(sorted(counts.items(), key=lambda kv: -kv[1]))
