"""Run the competitor tracker once.

    python run.py                      # live run (needs internet)
    python run.py --fixture FILE.xml   # offline run from a sample feed
    python run.py --dry-run            # print results, write nothing
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml

from tracker.classify import process
from tracker.report import render_daily, write_reports
from tracker.sources import build_searches, fetch_all
from tracker.store import append_history, competitor_counts, dedupe, load_history

ROOT = Path(__file__).parent


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default=ROOT / "config.yaml", type=Path)
    ap.add_argument("--data", default=ROOT / "data", type=Path, help="folder for history CSV")
    ap.add_argument("--docs", default=ROOT / "docs", type=Path, help="folder for HTML reports")
    ap.add_argument("--fixture", help="read this local RSS file instead of the internet")
    ap.add_argument("--now", help="pretend the current time is this ISO time (testing)")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)

    cfg = yaml.safe_load(args.config.read_text(encoding="utf-8"))
    now = datetime.fromisoformat(args.now) if args.now else datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)

    searches = build_searches(cfg)
    raw, errors = fetch_all(searches, fixture=args.fixture)
    history_path = args.data / "tracker.csv"
    history = load_history(history_path)
    items = dedupe(process(raw, cfg, now), history, now)

    print(f"{len(searches)} searches, {len(raw)} raw items, {len(items)} new relevant items, {len(errors)} errors")
    for it in sorted(items, key=lambda x: -x.score)[:10]:
        print(f"  [{it.score:>4g}] {it.category:<10} {it.title[:90]}")
    for e in errors:
        print(f"  ERROR {e}", file=sys.stderr)

    if len(errors) == len(searches):
        print("Every feed failed: check the internet connection or Google News.", file=sys.stderr)
        return 1
    if args.dry_run:
        return 0

    append_history(history_path, items, now)
    counts = competitor_counts(load_history(history_path), now)
    html = render_daily(items, cfg, counts, now, errors, len(searches))
    path = write_reports(args.docs, html, now)
    print(f"Report written to {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
