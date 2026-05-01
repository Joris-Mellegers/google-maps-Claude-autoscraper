# Sales Pipeline — Lead Processing & Cold Call System

## Overview

```
Scrape → Enrich → Prioritize → Call → Follow-up (WhatsApp / Email)
```

---

## Phase 1: Enrich (`enrich.py`)

For every lead with a website, fetch and add columns:

| Column | Source | Example |
|---|---|---|
| `mobile_score` | Google PageSpeed API (free) | 34 |
| `desktop_score` | Google PageSpeed API | 61 |
| `https` | HTTP check | False |
| `platform` | HTTP headers / HTML | wix |
| `copyright_year` | Footer regex | 2019 |
| `load_time_ms` | Response timing | 4800 |

Needs a free Google API key (PageSpeed Insights, Google Cloud Console, ~2 min setup).

---

## Phase 2: Prioritize (`prioritize.py`)

Assign `call_priority` 1–5 and sort the call list:

| Priority | Condition | Pitch angle |
|---|---|---|
| 1 | No website | "Not online yet" |
| 2 | Facebook/social only | "You need more than a Facebook page" |
| 3 | Score < 40 or no HTTPS | "Google is penalizing your site" |
| 4 | Score 40–65 or copyright year < 2021 | "Outdated and slow" |
| 5 | Score > 65 | Harder sell, still worth trying |

Output: `data/output/{province}_{niche}_calllist.csv`

---

## Phase 3: Call Loop (`call.py`)

Terminal CLI that walks through the call list one lead at a time.

### Lead card display

```
[3/47] PRIORITEIT 1 — GEEN WEBSITE
──────────────────────────────────────
Naam:      Hoveniersbedrijf De Vries
Telefoon:  06-12345678
Adres:     Kerkstraat 12, Rotterdam
Reviews:   18 ⭐ 4.2
Website:   —
──────────────────────────────────────
[i] Interested  [v] Voicemail  [n] No answer  [x] Not interested  [s] Skip
```

One keypress → logs outcome + timestamp → moves to next lead.

### Outcome tracking columns (added to calllist.csv)

- `called_at` — timestamp
- `status` — interested / voicemail / no-answer / not-interested / DNC / callback
- `callback_date`
- `notes`

---

## Phase 4: Follow-up (automated after keypress)

### Decision tree

```
Interested?
    → Has phone number?
        → Send WhatsApp (Playwright on WhatsApp Web, pre-filled message)
        → No WhatsApp → send Email (Gmail SMTP)
    → Log sent_at timestamp

Voicemail?
    → Schedule callback (X days)
    → Optional: WhatsApp "I just tried to call you about your website..."

No answer?
    → Add to callback queue, retry later
```

### WhatsApp automation (no API needed)

WhatsApp Web supports a direct URL with pre-filled message text:

```
https://web.whatsapp.com/send?phone=316XXXXXXXX&text=Goedemiddag...
```

Playwright opens this in your logged-in WhatsApp Web session and auto-clicks Send.
Uses your own 06 number. Free, no API approval required.

### Email fallback

Gmail SMTP or Gmail API. Personalized HTML template filled with lead data.

---

## Phase 5: Claude-generated messages (`message.py`)

Before sending, one Claude API call generates a personalized message based on lead data:

- No website → *"We zagen dat u nog geen website heeft..."*
- Wix score 34 → *"Uw website scoort 34/100 op Google's snelheidstest..."*
- No HTTPS → *"Bezoekers zien een beveiligingswaarschuwing op uw site..."*

Costs fractions of a cent per lead. Feels hand-written.

---

## Full File Structure

```
autoscrape/
├── main.py              # Existing scrape CLI
├── enrich.py            # PageSpeed + platform + HTTPS enrichment
├── prioritize.py        # Scoring + call list generation
├── call.py              # Call loop CLI
├── whatsapp.py          # Playwright → WhatsApp Web automation
├── email.py             # Gmail SMTP sender
├── message.py           # Claude API message generator
└── data/
    ├── raw/
    ├── output/
    │   └── {province}_{niche}_calllist.csv
    └── tracking/
```

---

## Calling from PC

**Best option: Windows Phone Link** (built into Windows 11)

1. Install **Link to Windows** app on your Android (the prepaid SIM phone)
2. Open **Phone Link** on your PC (Start menu → Phone Link)
3. Pair via Bluetooth or Wi-Fi
4. Make and receive calls directly from your PC keyboard/headset
5. See and reply to WhatsApp notifications from PC

This means: call list open in terminal, make calls via Phone Link, log outcome with one keypress — all without touching your phone.

**Alternative: scrcpy** (full phone mirror on PC, open source)
```
scrcpy --no-video --otg   # audio + control only
```

---

## What's needed to start building

- [ ] Google PageSpeed API key (free, Google Cloud Console)
- [ ] Offer template / core pitch (1-2 sentences in Dutch)
- [ ] Gmail address for SMTP sending
- [ ] WhatsApp Web logged in on PC browser
- [ ] Prepaid SIM Android phone paired via Phone Link
