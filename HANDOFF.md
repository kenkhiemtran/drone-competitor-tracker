# Handoff guide

This tracker is built to keep running after its creator leaves. Nothing depends on a
personal account, password or API key. Use this checklist when handing it over.

## 1. Move the repo to the company (5 minutes)

1. Current owner: **Settings → General → Danger Zone → Transfer ownership** → choose the
   Lorica GitHub organization (or a teammate's account).
2. New owner: open the **Actions** tab and confirm workflows are enabled. GitHub sometimes
   pauses them after a transfer. Click **Enable workflows** if asked.
3. New owner: **Actions → Daily competitor tracker → Run workflow** once to confirm it works.
4. If GitHub Pages was on, re-check **Settings → Pages** (the link changes with the owner name).

## 2. Who gets notified when something breaks

GitHub emails the people who **watch** the repo when a scheduled run fails.
Have at least one Lorica teammate click **Watch → All activity**.

## 3. Routine care (about 10 minutes a month)

| Task | How |
|---|---|
| Add or drop a competitor | Edit `competitors` in `config.yaml` |
| Too much noise | Raise `min_score`, or add words to `exclude` |
| Missing stories | Lower `min_score`, or add searches under `topics` |
| Check it's alive | The newest file in `docs/reports/` should be today's or yesterday's |

## 4. Known limits

- **Source:** Google News RSS only (public headlines). It can miss paywalled trade press.
  Add a site's RSS link under `feeds` in `config.yaml` to include it.
- **Inactivity:** GitHub pauses scheduled workflows in public repos after 60 days without
  repository activity. The daily report commit normally counts as activity. If runs stop,
  re-enable the workflow on the Actions tab.
- **Schedule:** runs at 15:17 UTC (7:17 AM Pacific standard time). Change the `cron` line
  in `.github/workflows/daily-tracker.yml` to move it.
- **Accuracy:** relevance scoring is keyword-based. It's a reading list, not analysis.
  Always open the original article.

## 5. If a run fails

1. **Actions** tab → open the failed run → read the red step.
2. **"Offline self-test" failed:** someone broke the code or `config.yaml` formatting.
   Undo the last change to `config.yaml` (check indentation and quotes).
3. **"Run tracker" failed with "Every feed failed":** Google News was unreachable. Usually
   temporary; the next day's run will catch up (it looks back 48 hours).
4. Anything else: run `python -m pytest -q` locally to see which part broke.

## 6. Ideas for the next owner

- Email or Slack the top 5 stories each morning (add an output step to `run.py`).
- Pull U.S. contract awards from SAM.gov or USAspending (free APIs).
- Add a weekly summary page with trend charts from `data/tracker.csv`.
