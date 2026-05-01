# Autoscrape

Google Maps lead scraper for Dutch niches. Searches Google Maps by niche + area, uses the **Instant Data Scraper** Chrome extension to capture all results, then merges them into a cumulative, deduplicated CSV per province — sorted by review count ascending (least reviews = least competition).

Designed to be run with **Claude Code** via the `/autoscrape` skill.

---

## Requirements

- Windows (paths use `%LOCALAPPDATA%`)
- Python 3.10+
- Google Chrome with the [Instant Data Scraper](https://chrome.google.com/webstore/detail/instant-data-scraper/ofaokhiedipichpaobibbnahnkdoiiah) extension installed

---

## Installation

```bash
pip install -r requirements.txt
playwright install chromium
```

---

## Setup

**1. Install the Chrome extension**

Install [Instant Data Scraper](https://chrome.google.com/webstore/detail/instant-data-scraper/ofaokhiedipichpaobibbnahnkdoiiah) in your regular Chrome browser. The scraper reads it from your existing Chrome profile.

**2. Create the data directories**

```bash
mkdir -p data/raw/processed data/output data/tracking
```

**3. (Optional) Install the Claude Code skill**

Copy the skill to your Claude Code skills folder so you can run `/autoscrape` from Claude Code:

```
copy .claude\skills\autoscrape\SKILL.md %USERPROFILE%\.claude\skills\autoscrape\SKILL.md
```

Then open `.claude\skills\autoscrape\SKILL.md` and replace `<path-to-your-autoscrape-clone>` with the actual path to this repo.

---

## Usage

### With Claude Code (recommended)

Open this folder in Claude Code and run:

```
/autoscrape loodgieters noord-holland
```

Claude handles the full flow: opens Chrome, scrolls results, filters irrelevant rows, downloads the CSV, processes it, and updates tracking.

### Manual

```bash
# 1. Scrape a city
python browser.py --niche loodgieters --area Amsterdam

# 2. When prompted, write row indices to remove (or "none" to keep all):
echo "none" > data/raw/.removal_response.txt

# 3. Process the downloaded CSV into the cumulative output
python processor.py --province noord-holland --niche loodgieters

# 4. Record the area as scraped
python -c "import tracker; tracker.record('noord-holland', 'loodgieters', 'Amsterdam', <total>)"
```

---

## Output

`data/output/{province}_{niche}.csv` — deduplicated leads, sorted by review count ascending.

| Field | Description |
|---|---|
| `name` | Business name |
| `address` | Street address |
| `phone` | Phone number |
| `website` | Website URL |
| `rating` | Google rating (1–5) |
| `review_count` | Number of reviews |

---

## Province slugs

`groningen` · `friesland` · `drenthe` · `overijssel` · `flevoland` · `gelderland` · `utrecht` · `noord-holland` · `zuid-holland` · `zeeland` · `noord-brabant` · `limburg`

---

## Project structure

```
autoscrape/
├── browser.py          # Playwright + Instant Data Scraper controller
├── processor.py        # CSV merge, dedup, sort
├── tracker.py          # JSON area-tracking
├── SALES_PIPELINE.md   # Plan for enrichment, prioritization, calling, follow-up
├── .claude/
│   └── skills/
│       └── autoscrape/ # Claude Code /autoscrape skill
└── data/
    ├── raw/            # Raw CSVs (gitignored)
    ├── output/         # Cumulative lead CSVs (gitignored)
    └── tracking/       # Scraping history JSONs (gitignored)
```
