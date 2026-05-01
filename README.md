# Autoscrape

Google Maps lead scraper for Dutch niches. Searches Google Maps by niche + area, uses the **Instant Data Scraper** Chrome extension to capture all results, then merges them into a cumulative, deduplicated CSV per province — sorted by review count ascending (least reviews = least competition).

**Requires [Claude Code](https://claude.com/claude-code).** This project is a skill for the Claude Code CLI agent — Claude reads the scraped business list, decides which rows are off-niche, and drives the full scrape → filter → process → track loop. Running the Python scripts directly without an AI agent is possible but leaves you to manually inspect every result.

---

## Requirements

- **Claude Code** — the CLI agent that runs the workflow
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

**3. Install the Claude Code skill**

Copy the skill to your Claude Code skills folder so you can run `/autoscrape` from Claude Code:

```
copy .claude\skills\autoscrape\SKILL.md %USERPROFILE%\.claude\skills\autoscrape\SKILL.md
```

Then open `%USERPROFILE%\.claude\skills\autoscrape\SKILL.md` and replace `<path-to-your-autoscrape-clone>` with the actual path to this repo.

---

## Usage

Open this folder in Claude Code and run:

```
/autoscrape loodgieters noord-holland
```

Or to auto-pick the next N unscraped cities from the coverage list:

```
/autoscrape zuid-holland volgende 3
```

Claude handles the full flow: opens Chrome, scrolls results, filters irrelevant rows by name/category, downloads the CSV, processes it, and updates tracking.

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
├── .claude/
│   └── skills/
│       └── autoscrape/ # Claude Code /autoscrape skill
└── data/
    ├── raw/            # Raw CSVs (gitignored)
    ├── output/         # Cumulative lead CSVs (gitignored)
    └── tracking/       # Scraping history JSONs (gitignored)
```
