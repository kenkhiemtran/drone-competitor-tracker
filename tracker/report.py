"""Write the daily HTML report and the index page (docs/)."""
from __future__ import annotations

from datetime import datetime
from html import escape
from pathlib import Path

from .sources import Item

CSS = """
body{font-family:-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;max-width:960px;margin:32px auto;padding:0 16px;color:#1f2328;line-height:1.5}
h1{font-size:26px;margin-bottom:4px}h2{font-size:19px;margin-top:32px;border-bottom:1px solid #d0d7de;padding-bottom:4px}
.muted{color:#656d76;font-size:14px}.pill{display:inline-block;background:#eef2f7;border-radius:10px;padding:1px 8px;font-size:12px;margin-right:4px}
.comp{background:#fff1e0}.score{font-variant-numeric:tabular-nums;color:#656d76;font-size:13px}
table{border-collapse:collapse;width:100%;font-size:14px}td,th{text-align:left;padding:6px 8px;border-bottom:1px solid #eaeef2;vertical-align:top}
.summary{display:flex;gap:12px;flex-wrap:wrap;margin:16px 0}.card{border:1px solid #d0d7de;border-radius:8px;padding:8px 14px;min-width:120px}
.card b{display:block;font-size:22px}a{color:#0969da;text-decoration:none}a:hover{text-decoration:underline}
"""


def _row(it: Item) -> str:
    pills = "".join(f'<span class="pill comp">{escape(c)}</span>' for c in it.competitors)
    if it.outlets > 1:
        pills += f'<span class="pill">+{it.outlets - 1} more outlets</span>'
    date = it.published.strftime("%b %d") if it.published else ""
    return (f"<tr><td class='muted'>{date}</td><td><a href='{escape(it.link)}'>{escape(it.title)}</a>"
            f"<div class='muted'>{escape(it.source)} {pills}</div></td>"
            f"<td class='score'>{it.score:g}</td></tr>")


def region_of(title: str, regions: dict[str, list[str]]) -> str:
    low = title.lower()
    for name, words in regions.items():
        if any(w.lower() in low for w in words):
            return name
    return "Other areas"


def _by_region(rows: list[Item], regions: dict[str, list[str]], per_region: int = 4) -> str:
    groups: dict[str, list[Item]] = {}
    for it in rows:
        groups.setdefault(region_of(it.title, regions), []).append(it)
    order = sorted(groups, key=lambda g: (g == "Other areas", -sum(i.outlets for i in groups[g])))
    out = []
    for g in order:
        items = groups[g]
        coverage = sum(i.outlets for i in items)
        out.append(f"<h3 style='font-size:16px;margin:18px 0 4px'>{escape(g)} "
                   f"<span class='muted'>· {len(items)} stories, {coverage} articles</span></h3>"
                   "<table>" + "".join(_row(i) for i in items[:per_region]) + "</table>")
        if len(items) > per_region:
            out.append(f"<p class='muted'>+{len(items) - per_region} more in data/tracker.csv</p>")
    return "".join(out)


def render_daily(items: list[Item], cfg: dict, counts: dict[str, int], now: datetime,
                 errors: list[str], searches_run: int) -> str:
    cats = cfg.get("categories", {})
    limit = cfg.get("max_items_per_section", 15)
    by_cat: dict[str, list[Item]] = {c: [] for c in cats}
    for it in items:
        by_cat.setdefault(it.category, []).append(it)

    cards = "".join(
        f"<div class='card'><b>{len(by_cat.get(c, []))}</b><span class='muted'>{escape(v['label'])}</span></div>"
        for c, v in cats.items())

    top = sorted(items, key=lambda x: -x.score)[:5]
    top_html = ("<table>" + "".join(_row(i) for i in top) + "</table>") if top else "<p class='muted'>No new items today.</p>"

    sections = []
    regions = cfg.get("regions") or {}
    for c, v in cats.items():
        rows = sorted(by_cat.get(c, []), key=lambda x: -x.score)
        if c == "attack" and regions and rows:
            body = _by_region(rows, regions)
        elif rows:
            body = ("<table><tr><th>Date</th><th>Headline</th><th>Score</th></tr>"
                    + "".join(_row(i) for i in rows[:limit]) + "</table>")
        else:
            body = "<p class='muted'>Nothing new.</p>"
        sections.append(f"<h2>{escape(v['label'])}</h2>{body}")

    trend = "".join(f"<tr><td>{escape(k)}</td><td>{n}</td></tr>" for k, n in counts.items()) \
        or "<tr><td class='muted' colspan=2>No mentions yet.</td></tr>"

    err_html = ""
    if errors:
        err_html = ("<h2>Feeds that failed today</h2><ul class='muted'>"
                    + "".join(f"<li>{escape(e)}</li>" for e in errors) + "</ul>")

    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Competitor tracker: {now:%Y-%m-%d}</title><style>{CSS}</style></head><body>
<p class="muted"><a href="index.html">← All reports</a></p>
<h1>Maritime &amp; counter-drone competitor tracker</h1>
<p class="muted">{now:%A, %B %d, %Y} · {len(items)} new items from {searches_run} searches · generated {now:%H:%M} UTC</p>
<div class="summary">{cards}</div>
<h2>Top stories</h2>{top_html}
{''.join(sections)}
<h2>Competitor mentions, last 30 days</h2><table><tr><th>Company</th><th>New items</th></tr>{trend}</table>
{err_html}
<p class="muted" style="margin-top:40px">Automated summary of public news headlines (Google News RSS). Check each source before relying on it.
Settings live in <code>config.yaml</code>.</p>
</body></html>"""


def write_reports(docs: Path, html: str, now: datetime) -> Path:
    daily_dir = docs / "reports"
    daily_dir.mkdir(parents=True, exist_ok=True)
    path = daily_dir / f"{now:%Y-%m-%d}.html"
    path.write_text(html.replace('href="index.html"', 'href="../index.html"'), encoding="utf-8")
    _write_index(docs, html, now)
    return path


def _write_index(docs: Path, latest_html: str, now: datetime) -> None:
    reports = sorted((docs / "reports").glob("*.html"), reverse=True)
    links = "".join(f"<li><a href='reports/{p.name}'>{p.stem}</a></li>" for p in reports)
    archive = f"<h2>Archive</h2><ul>{links}</ul>"
    # The index shows the latest report with the archive appended.
    page = latest_html.replace('<p class="muted"><a href="index.html">← All reports</a></p>', "")
    page = page.replace("</body></html>", f"{archive}</body></html>")
    (docs / "index.html").write_text(page, encoding="utf-8")
