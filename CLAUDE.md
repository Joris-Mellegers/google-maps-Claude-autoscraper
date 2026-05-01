# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What This Project Does

Autoscrape is a Google Maps lead scraping workflow. It controls Chrome via Playwright to search Google Maps, activates the **Instant Data Scraper** Chrome extension (ID: `ofaokhiedipichpaobibbnahnkdoiiah`) to collect business listings, then processes results into cumulative CSV files organized by Dutch province and niche — sorted by review count ascending (least reviews = least competition).

## Project Structure

```
autoscrape/
├── main.py          # Interactive CLI entry point
├── browser.py       # Playwright + extension controller
├── processor.py     # CSV merge, dedup, sort
├── tracker.py       # JSON area-tracking read/write
├── requirements.txt
└── data/
    ├── raw/         # Raw CSVs moved from Downloads after each scrape
    ├── output/      # Cumulative province_niche.csv files
    └── tracking/    # province_niche.json — list of scraped areas with timestamps
```

## Setup

```bash
pip install -r requirements.txt
playwright install chromium
```

## Running

```bash
python main.py
```

The session flow:
1. Ask user: niche (e.g. `loodgieters`) and province
2. Load tracking JSON → show already-scraped areas
3. Ask which city/area to scrape next
4. Open Chrome, navigate Google Maps, scroll results, activate Instant Data Scraper
5. User removes irrelevant rows in extension UI, then downloads CSV
6. Script detects new CSV in `~/Downloads`, moves to `data/raw/`
7. Merge into cumulative CSV, dedup, sort ascending by `review_count`
8. Update tracking JSON
9. Ask: scrape another area or stop?

## Browser Automation (`browser.py`)

Uses `playwright.sync_api` with a **persistent Chrome context** so the extension stays loaded across sessions.

### Extension path (Windows)
```
%LOCALAPPDATA%\Google\Chrome\User Data\Default\Extensions\ofaokhiedipichpaobibbnahnkdoiiah\
```
`browser.py` resolves this at runtime via `os.environ["LOCALAPPDATA"]`. Get the version subfolder with `os.listdir()` — there is exactly one subfolder.

### Launching with the extension
```python
import os
from pathlib import Path

local = Path(os.environ["LOCALAPPDATA"])
profile_dir = local / "autoscrape-profile"

context = p.chromium.launch_persistent_context(
    str(profile_dir),
    headless=False,
    args=[
        f"--disable-extensions-except={ext_path}",
        f"--load-extension={ext_path}",
    ]
)
```
Use a dedicated profile dir (`autoscrape-profile` inside `%LOCALAPPDATA%`) — do **not** use the main Chrome profile, it causes conflicts when Chrome is already running.

### Google Maps search URL
```
https://www.google.com/maps/search/{niche}+{area}
```
URL-encode spaces as `+`. Wait for `[role="feed"]` before scrolling.

### Critical: scroll results to bottom before activating extension
```python
feed = page.locator('[role="feed"]')
prev_height = 0
while True:
    page.keyboard.press("End")
    feed.evaluate("el => el.scrollTo(0, el.scrollHeight)")
    page.wait_for_timeout(2000)
    height = feed.evaluate("el => el.scrollHeight")
    if height == prev_height:
        break
    prev_height = height
```
Instant Data Scraper only captures what has been rendered — skipping this step gives incomplete results.

### Opening the extension popup
```python
popup = context.new_page()
popup.goto("chrome-extension://ofaokhiedipichpaobibbnahnkdoiiah/popup.html")
```
From here, interact with the extension UI (click start, then download) via standard Playwright locators. The popup has a table preview, a crawl button, and a download CSV button. Inspect element labels at runtime if selectors change.

### Detecting the downloaded CSV
Poll `~/Downloads` for a new `.csv` file:
```python
before = set(Path.home().glob("Downloads/*.csv"))
# ... trigger download in popup ...
while True:
    after = set(Path.home().glob("Downloads/*.csv"))
    new = after - before
    if new:
        new_file = sorted(new, key=lambda f: f.stat().st_mtime)[-1]
        break
    time.sleep(1)
```

## Data Processing (`processor.py`)

Key fields to keep after raw CSV import: `name`, `address`, `phone`, `website`, `rating`, `review_count`. Column names from Instant Data Scraper vary — map to canonical names by matching on substring (e.g. anything containing "review" → `review_count`).

Dedup key: `name` + `address` (normalized: lowercase, strip whitespace).  
Sort: `review_count` ascending (coerce to int, treat missing as 0).  
Output: `data/output/{province}_{niche}.csv`

## Area Tracking (`tracker.py`)

File: `data/tracking/{province}_{niche}.json`

```json
{
  "areas": [
    {"name": "Rotterdam", "scraped_at": "2026-04-30T14:23:00", "lead_count": 47},
    {"name": "Krimpen aan den IJssel", "scraped_at": "2026-04-30T15:01:00", "lead_count": 12}
  ]
}
```

## Dutch Provinces (canonical filename slugs)

`groningen`, `friesland`, `drenthe`, `overijssel`, `flevoland`, `gelderland`, `utrecht`, `noord-holland`, `zuid-holland`, `zeeland`, `noord-brabant`, `limburg`

## Coverage Strategy

When a user says they want to cover a province, think beyond just major cities — suburbs and satellite towns often have less-contested leads (fewer reviews). Suggest a mix: main city first, then surrounding municipalities. Example for Zuid-Holland: Rotterdam → Krimpen aan den IJssel → Capelle aan den IJssel → Schiedam → Vlaardingen → Delft → etc.
