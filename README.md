# Lorica competitor tracker

A daily news tracker for the maritime security and counter-drone market. Every morning it
searches public news (Google News RSS) and writes a ranked HTML report covering:

| Section | What it watches |
|---|---|
| Competitor news | D-Fend Solutions, MARSS, Drone Defence, Sentrycs, DroneShield, Dedrone, Robin Radar |
| Maritime drone peers | Seasats, Saronic |
| Drone attacks on ships | Attacks on tankers and cargo ships (Black Sea, Red Sea, etc.) |
| Contracts and procurement | Navy, coast guard and port counter-drone contracts |
| Funding rounds | Counter-drone and maritime autonomy fundraising |
| Customer demand | Shipowners, war-risk insurers, P&I clubs and ports talking about drone threats |

**Live report:** https://kenkhiemtran.github.io/drone-competitor-tracker/ (updates every morning)

**No accounts, passwords or API keys are needed.** It runs for free on GitHub Actions.

## Read the reports

- **Latest report:** `docs/index.html` (open it from GitHub or download it).
- **Every past day:** `docs/reports/YYYY-MM-DD.html`.
- **Full history as a spreadsheet:** `data/tracker.csv` (opens in Excel or Google Sheets).
- **Web page:** GitHub Pages is on (Settings → Pages → "Deploy from a branch" → `main` / `/docs`).
  If the repo moves to a new owner, the link changes to `https://NEW-OWNER.github.io/drone-competitor-tracker/`.
  Pages is free for public repos; private repos need a paid GitHub plan.

## Change what it tracks

Edit `config.yaml` on GitHub (pencil icon), then commit. No coding needed:

- add a company under `competitors` (name, search query, aliases)
- add or remove searches under `topics`
- raise `min_score` for fewer, sharper items, or lower it for more
- add words to `exclude` to block recurring junk

## Run it now

GitHub → **Actions** tab → **Daily competitor tracker** → **Run workflow**. A new report
appears in `docs/` about a minute later.

## Run it on a computer (optional)

```bash
pip install -r requirements.txt
python run.py --dry-run        # preview, writes nothing
python run.py                  # full run
python -m pytest -q            # offline tests, no internet needed
```

## How it works

1. `tracker/sources.py` turns each company and topic into a Google News search and reads the RSS feed.
2. `tracker/classify.py` cleans headlines, drops irrelevant or old items, tags competitors and scores relevance.
3. `tracker/store.py` removes duplicates (including the same story from different outlets) and appends to `data/tracker.csv`.
4. `tracker/report.py` writes the daily HTML report and the index page.
5. `.github/workflows/daily-tracker.yml` runs all of this every morning and commits the results.

Handing this over to someone else? See **HANDOFF.md**.

*Built by Ken Tran. Headlines are automated from public sources: check the original article before relying on it.*
