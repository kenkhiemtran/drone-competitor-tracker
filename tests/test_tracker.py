"""Offline tests: run with `python -m pytest -q`. No internet needed."""
from datetime import datetime, timezone
from pathlib import Path

import yaml

import run
from tracker.classify import detect_competitors, process, split_source
from tracker.sources import Search, build_searches, parse_feed
from tracker.store import dedupe, load_history

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = str(ROOT / "tests" / "fixtures" / "sample_feed.xml")
NOW = datetime(2026, 12, 21, 15, 0, tzinfo=timezone.utc)
CFG = yaml.safe_load((ROOT / "config.yaml").read_text())


def _items(category="attack", competitor=None):
    return parse_feed(FIXTURE, Search(category, "test", "x", competitor))


def test_config_builds_searches():
    searches = build_searches(CFG)
    assert len(searches) == len(CFG["competitors"]) + sum(len(v) for v in CFG["topics"].values())
    assert all("news.google.com" in s.url for s in searches)


def test_split_source():
    assert split_source("Big news - Example Wire", "Example Wire") == ("Big news", "Example Wire")
    assert split_source("No publisher here", "") == ("No publisher here", "")


def test_competitor_detection_uses_word_boundaries():
    comps = CFG["competitors"]
    assert detect_competitors("D-Fend launches EnforceAir update", comps) == ["D-Fend Solutions"]
    assert detect_competitors("MARSSHALL plan announced", comps) == []


def test_filters_exclusions_old_and_irrelevant():
    titles = {i.title for i in process(_items("attack"), CFG, NOW)}
    assert "Tanker hit by drone strike in Black Sea, crew unharmed" in titles
    assert not any("Mars rover" in t for t in titles)          # excluded word
    assert not any("Red Sea" in t for t in titles)              # too old
    assert not any("parks budget" in t for t in titles)          # irrelevant


def test_company_search_requires_company_name():
    kept = process(_items("competitor", "DroneShield"), CFG, NOW)
    assert kept == []  # fixture never names DroneShield
    kept = process(_items("competitor", "D-Fend Solutions"), CFG, NOW)
    assert kept and all("D-Fend Solutions" in i.competitors for i in kept)


def test_dedupe_removes_near_identical_headlines():
    kept = dedupe(process(_items("competitor", "D-Fend Solutions"), CFG, NOW), [], NOW)
    assert len(kept) == 1


def test_same_event_from_many_outlets_is_merged():
    from tracker.sources import Item
    def mk(t):
        return Item(t, "https://example.com", "Example", "", NOW, "attack", "q")
    a = mk("21 Indian seafarers safe after Iraq drone attack, 19 after Red Sea tanker hit")
    b = mk("40 Indian seafarers safe after drone strike near Iraq, attack in Red Sea")
    c = mk("Tanker struck by drone near Odesa")
    for x in (a, b, c):
        x.score = 5
    kept = dedupe([a, b, c], [], NOW)
    assert len(kept) == 2 and max(i.outlets for i in kept) == 2


def test_case_sensitive_company_name():
    comps = CFG["competitors"]
    assert detect_competitors("Drone Defence wins port deal", comps) == ["Drone Defence"]
    assert detect_competitors("Colombia seeks drone defence help", comps) == []


def test_attack_section_requires_a_ship():
    from tracker.sources import Item
    land = Item("Houthi drone attack hits gas plant", "https://example.com", "Ex", "", NOW, "attack", "q")
    sea = Item("Drone attack hits tanker off Yemen", "https://example.com", "Ex", "", NOW, "attack", "q")
    kept = process([land, sea], CFG, NOW)
    assert [i.title for i in kept] == ["Drone attack hits tanker off Yemen"]


def test_full_offline_run_writes_report_and_is_repeatable(tmp_path):
    args = ["--fixture", FIXTURE, "--now", NOW.isoformat(),
            "--data", str(tmp_path / "data"), "--docs", str(tmp_path / "docs")]
    assert run.main(args) == 0
    history = load_history(tmp_path / "data" / "tracker.csv")
    assert 5 <= len(history) <= 7
    assert (tmp_path / "docs" / "index.html").exists()
    assert (tmp_path / "docs" / "reports" / "2026-12-21.html").exists()
    page = (tmp_path / "docs" / "index.html").read_text()
    assert "Top stories" in page and "Archive" in page

    # Running again the same day adds nothing new (no duplicates).
    assert run.main(args) == 0
    assert len(load_history(tmp_path / "data" / "tracker.csv")) == len(history)
