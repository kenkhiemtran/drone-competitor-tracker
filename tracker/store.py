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
          "score", "outlets", "title", "source", "link", "query"]

STOPWORDS = set("""a an the of in on at to for and or after as by with from is are was were be
its it this that new says said say over near off into amid about after up out""".split())


def title_key(title: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", title.lower()).strip()


def title_tokens(title: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", title.lower())
    return {w[:-1] if len(w) > 4 and w.endswith("s") else w
            for w in words if w not in STOPWORDS and len(w) > 2}


def same_story(a: set[str], b: set[str], loose: bool = False) -> bool:
    """True when two headlines very likely describe the same event.

    `loose` is used within a single day's results, where differently worded
    headlines about one incident are common. Across days the strict rule is
    used, so a new incident with similar wording is not mistaken for an old one.
    """
    if not a or not b:
        return False
    shared = len(a & b)
    overlap = shared / min(len(a), len(b))
    if shared / len(a | b) >= 0.5:
        return True
    if loose:
        return shared >= 4 and overlap >= 0.55
    return min(len(a), len(b)) >= 4 and overlap >= 0.75


def item_id(title: str) -> str:
    return hashlib.sha1(title_key(title).encode()).hexdigest()[:12]


def load_history(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def dedupe(items: list[Item], history: list[dict], now: datetime,
           similarity: float = 0.88, window_days: int = 3) -> list[Item]:
    """Keep one item per story.

    Drops headlines already in the history, and merges the same event reported
    by several outlets into one item (the highest-scoring one), counting how
    many outlets covered it.
    """
    seen_ids = {r["id"] for r in history}
    since = (now - timedelta(days=window_days)).date().isoformat()
    recent = [(title_key(r["title"]), title_tokens(r["title"]))
              for r in history if r.get("first_seen", "") >= since]
    unique: list[Item] = []
    kept_tokens: list[set[str]] = []
    for it in sorted(items, key=lambda x: -x.score):
        key, toks = title_key(it.title), title_tokens(it.title)
        if item_id(it.title) in seen_ids:
            continue
        if any(SequenceMatcher(None, key, k).ratio() >= similarity or same_story(toks, t)
               for k, t in recent):
            continue  # already reported on an earlier day
        match = next((i for i, t in enumerate(kept_tokens)
                      if unique[i].category == it.category and same_story(toks, t, loose=True)), None)
        if match is not None:
            unique[match].outlets += 1  # same story, another outlet
            seen_ids.add(item_id(it.title))
            continue
        seen_ids.add(item_id(it.title))
        kept_tokens.append(toks)
        unique.append(it)
    return unique


def _upgrade_columns(path: Path) -> None:
    """If an older CSV lacks newer columns, rewrite it with the current header."""
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames == FIELDS:
            return
        rows = list(reader)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "1" if k == "outlets" else "") for k in FIELDS})


def append_history(path: Path, items: list[Item], now: datetime) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    new_file = not path.exists()
    if not new_file:
        _upgrade_columns(path)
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
                "outlets": it.outlets,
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
