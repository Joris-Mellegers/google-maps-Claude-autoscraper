---
name: autoscrape
description: Google Maps lead scraper for Dutch niches. Uses Playwright + Instant Data Scraper Chrome extension to collect business leads, then processes them into cumulative province+niche CSV files sorted by review count (least to most).
argument-hint: "[niche] [province] [next N]"
allowed-tools: Bash, Read, Write, Edit, Glob, Grep, TodoWrite
user-invocable: true
---

# /autoscrape — Google Maps Lead Scraper

> **Setup:** update `AUTOSCRAPE_DIR` below to the folder where you cloned this repo.

**Project root:** `<path-to-your-autoscrape-clone>`

This skill runs an interactive lead scraping session. It controls Chrome via Playwright to search Google Maps, activates the Instant Data Scraper extension, reviews the results in-terminal (Claude removes irrelevant rows directly in the extension before export), then processes results into a cumulative, deduplicated CSV per Dutch province+niche — sorted ascending by review count.

---

## Step 0 — Preflight

```bash
cd "<path-to-your-autoscrape-clone>" && python -c "import playwright, pandas; print('OK')"
```

If it fails, run:
```bash
pip install -r requirements.txt && playwright install chromium
```

Verify data directories exist:
```bash
ls data/
```
Should show `raw/`, `output/`, `tracking/`. If missing:
```bash
mkdir -p data/raw/processed data/output data/tracking
```

Check the extension is installed (Windows):
```bash
ls "$LOCALAPPDATA/Google/Chrome/User Data/Default/Extensions/ofaokhiedipichpaobibbnahnkdoiiah/"
```
If missing, tell the user to install **Instant Data Scraper** from the Chrome Web Store.

---

## Step 1 — Session Setup

If no args were passed, ask:
1. **Niche** — e.g. `loodgieters`, `dakdekkers`, `schilders`, `elektriciens`, `hoveniers`
2. **Province** — canonical slug: `groningen`, `friesland`, `drenthe`, `overijssel`, `flevoland`, `gelderland`, `utrecht`, `noord-holland`, `zuid-holland`, `zeeland`, `noord-brabant`, `limburg`
3. **First area/city** — e.g. `Rotterdam`, `Krimpen aan den IJssel`

If args like `volgende 3` are passed ("next 3"), load the tracking JSON to find already-scraped areas and automatically pick the next N unscraped areas from the coverage list.

Load and show already-scraped areas:
```bash
cd "<path-to-your-autoscrape-clone>" && python -c "import tracker; print('Already scraped:', tracker.get_scraped_areas('{province}', '{niche}'))"
```

---

## Step 2 — Run the Scrape

```bash
cd "<path-to-your-autoscrape-clone>" && python browser.py --niche "{niche}" --area "{area}"
```

### What browser.py does (do not modify this flow)

1. Opens Chrome with the Instant Data Scraper extension loaded in a dedicated profile (`autoscrape-profile` in `%LOCALAPPDATA%`)
2. Navigates to `https://www.google.com/maps/search/{niche}+{area}`
3. Handles the Dutch/English cookie consent banner automatically
4. Scrolls the results feed (`[role="feed"]`) to the bottom — uses double-stall detection (2 consecutive unchanged heights = done)
5. Opens the extension popup as a new tab: `chrome-extension://ofaokhiedipichpaobibbnahnkdoiiah/popup.html`
6. Extracts all rows from the Handsontable grid and prints a numbered list:
   ```
   === 87 results scraped ===
     0: Loodgietersbedrijf Bakker       | Loodgieter
     1: Installatiebedrijf Van Dijk      | Cv-installateur
     2: Bakkerij De Hoek                 | Bakkerij
   ...
   ```
7. Saves table to `data/raw/.pending_review.json` and waits up to 300s for `data/raw/.removal_response.txt`
8. **Claude reads the output, identifies irrelevant rows, and writes the indices** to `.removal_response.txt` (e.g. `echo "2,15" > data/raw/.removal_response.txt`)
9. `browser.py` removes those rows from the Handsontable via `hot.alter('remove_row', idx)`
10. Clicks `#csv` — only kept rows are in the download
11. Saves the CSV to `data/raw/{timestamp}_{filename}.csv`

### Extension popup selectors (confirmed from source)
- `#content` — main UI container (hidden during initial `#wait` state)
- `#csv` — downloads CSV via FileSaver.js (triggers browser download)
- `.htCore tbody tr` — Handsontable rows
- `#hot` — Handsontable container (`#hot.__hotInstance` = the Handsontable API instance)

### Removing irrelevant rows
After `[TABLE_READY]` appears, Claude reads `.pending_review.json`, identifies non-niche rows by name/category, and writes:
```bash
echo "2,15,33" > "data/raw/.removal_response.txt"   # remove these rows
echo "none" > "data/raw/.removal_response.txt"        # keep all
```

### Manual fallback
If the extension popup fails to load, browser.py prints instructions and exits. Tell the user to close Chrome, check the extension is installed, and retry.

---

## Step 3 — Process the CSV

```bash
cd "<path-to-your-autoscrape-clone>" && python processor.py --province "{province}" --niche "{niche}"
```

processor.py will:
- Read all `*.csv` files from `data/raw/`
- Map column names by value-pattern detection to: `name`, `address`, `phone`, `website`, `rating`, `review_count`
- Merge with existing `data/output/{province}_{niche}.csv` (if it exists)
- Deduplicate on normalized `name + address`
- Sort ascending by `review_count`
- Print: `+{new} new | -{dupes} dupes | {total} total unique leads`
- Save to `data/output/{province}_{niche}.csv` (UTF-8 BOM for Excel compatibility)
- Archive processed raw files to `data/raw/processed/`

---

## Step 4 — Update Tracking

After processor.py prints the total lead count, record the area:

```bash
cd "<path-to-your-autoscrape-clone>" && python -c "import tracker; tracker.record('{province}', '{niche}', '{area}', {total_leads})"
```

---

## Step 5 — Continue or Stop

Show a summary:
- `{area}` done — `{total_leads}` total unique leads in `{province}_{niche}.csv`
- Already scraped this session: [list]

Ask: "Scrape another area in {province} for {niche}, or stop?"

If continuing, ask which area, go back to Step 2.

---

## Coverage Tips

Prioritize satellite towns over city centers — less competition (fewer reviews = more opportunity):

- **Zuid-Holland:** Rotterdam → Krimpen aan den IJssel → Capelle aan den IJssel → Schiedam → Vlaardingen → Delft → Zoetermeer → Dordrecht
- **Noord-Holland:** Amsterdam → Zaandam → Purmerend → Alkmaar → Haarlem → Hoorn → Amstelveen
- **Noord-Brabant:** Eindhoven → Helmond → Tilburg → Breda → Den Bosch → Oss

Always show the tracking JSON before suggesting next areas to avoid re-scraping.

---

## Known Quirks

- **Scroll before extension** — mandatory. Google Maps lazy-loads; the extension only captures rendered results. Skipping gives ~20 instead of 100+ results.
- **Chrome profile conflicts** — Never use the main Chrome user data dir. `autoscrape-profile` in `%LOCALAPPDATA%` is the dedicated dir. If Chrome is already running with that profile, it will error — close it first.
- **`#hot.__hotInstance`** — How Handsontable stores its instance on the DOM element. If row removal silently fails, the instance getter may have changed in a future extension version.
- **CSV column names** — Instant Data Scraper generates columns from Google Maps CSS class names, so they vary. processor.py uses value-pattern detection (ratings look like `4,6`, phone numbers match Dutch patterns, etc.) to map them to canonical field names.
- **Review count format** — May appear as `"1.234"` or `"1,234 reviews"` — processor.py uses regex extraction to get the number.
- **Blank rows** — The extension sometimes includes 1-2 empty rows at the top. processor.py filters these out before merging.
