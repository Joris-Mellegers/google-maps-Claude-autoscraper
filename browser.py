import argparse, time, json, sys, os
from pathlib import Path
from urllib.parse import quote_plus, quote
from playwright.sync_api import sync_playwright

_local = Path(os.environ["LOCALAPPDATA"])
EXTENSION_DIR  = _local / "Google/Chrome/User Data/Default/Extensions/ofaokhiedipichpaobibbnahnkdoiiah"
PROFILE_DIR    = _local / "autoscrape-profile"
EXTENSION_ID   = "ofaokhiedipichpaobibbnahnkdoiiah"
PENDING_TABLE  = Path("data/raw/.pending_review.json")
REMOVAL_RESP   = Path("data/raw/.removal_response.txt")

def get_ext_path():
    versions = [d for d in EXTENSION_DIR.iterdir() if d.is_dir()]
    return str(sorted(versions)[-1])

def scroll_to_bottom(page):
    page.wait_for_selector('[role="feed"]', timeout=20000)
    feed = page.locator('[role="feed"]')
    prev = 0
    stall = 0
    for attempt in range(80):
        feed.evaluate("el => el.scrollTo(0, el.scrollHeight)")
        page.wait_for_timeout(2200)
        h = feed.evaluate("el => el.scrollHeight")
        if h == prev:
            stall += 1
            if stall >= 2:
                break
        else:
            stall = 0
            prev = h
        print(f"  Scroll pass {attempt + 1} — height: {h}px", end="\r", flush=True)
    print(f"\nScrolled to bottom ({prev}px)", flush=True)

def get_maps_tab_id(ctx, maps_page):
    """
    The extension popup (popup.js) reads `tabid` from its URL query string and uses
    chrome.tabs.sendMessage(tabid, ...) to talk to the Maps content script.

    To get the Chrome integer tab ID for the Maps page, we open a temporary extension
    page (which has chrome.tabs access), make Maps the active tab, then call
    chrome.tabs.query({active:true, currentWindow:true}) — this returns Maps.
    """
    helper = ctx.new_page()
    try:
        helper.goto(
            f"chrome-extension://{EXTENSION_ID}/popup.html?tabid=0&url=about%3Ablank",
            wait_until="domcontentloaded",
        )
        helper.wait_for_timeout(500)
        maps_page.bring_to_front()
        helper.wait_for_timeout(700)
        tab_id = helper.evaluate("""
            () => new Promise(resolve => {
                chrome.tabs.query({active: true, currentWindow: true}, function(tabs) {
                    resolve(tabs.length > 0 ? tabs[0].id : null);
                });
            })
        """)
        return tab_id
    finally:
        try:
            helper.close()
        except Exception:
            pass

def open_popup(ctx, maps_page):
    """
    Open the extension popup with the correct ?tabid=&url= params, exactly as
    background.js does when the toolbar icon is clicked. Then wait for #content
    to become visible (extension has loaded data from the Maps content script).
    """
    tab_id = get_maps_tab_id(ctx, maps_page)
    if tab_id is None:
        print("  Could not determine Maps tab ID via chrome.tabs.query", flush=True)
        return None

    print(f"  Maps tab ID: {tab_id}", flush=True)
    popup_url = (
        f"chrome-extension://{EXTENSION_ID}/popup.html"
        f"?tabid={tab_id}&url={quote(maps_page.url, safe='')}"
    )

    print(f"  Maps URL: {maps_page.url[:80]}", flush=True)

    maps_page.bring_to_front()
    maps_page.wait_for_timeout(500)

    popup = ctx.new_page()
    popup.goto(popup_url, wait_until="domcontentloaded")
    popup.wait_for_timeout(2000)

    # Debug: show page state before waiting
    try:
        print(f"  Popup landed at: {popup.url[:80]}", flush=True)
        print(f"  Page title: {popup.title()!r}", flush=True)
        wait_n    = popup.locator("#wait").count()
        content_n = popup.locator("#content").count()
        print(f"  DOM: #wait={wait_n} #content={content_n}", flush=True)
        if wait_n:
            d = popup.evaluate('() => getComputedStyle(document.getElementById("wait")).display')
            print(f"  #wait display: {d}", flush=True)
        if content_n:
            d = popup.evaluate('() => getComputedStyle(document.getElementById("content")).display')
            print(f"  #content display: {d}", flush=True)
    except Exception as dbg_e:
        print(f"  Debug error: {dbg_e}", flush=True)

    try:
        # Can't use state="visible" — Bootstrap's floated col-xs-* children give
        # #content zero height even when display:block, so Playwright sees it as
        # invisible. Check the computed display property directly instead.
        popup.wait_for_function(
            '() => { var el = document.getElementById("content"); '
            'return el && window.getComputedStyle(el).display === "block"; }',
            timeout=25000,
        )
        print("  Extension loaded data.", flush=True)
        popup.wait_for_timeout(1500)
        return popup
    except Exception as e:
        print(f"  Popup wait failed: {e}", flush=True)
        popup.close()
        return None

def extract_table(popup):
    headers = popup.locator(".htCore thead th").all_inner_texts()
    rows = []
    for el in popup.locator(".htCore tbody tr").all():
        rows.append(el.locator("td").all_inner_texts())
    return headers, rows

def print_table_summary(headers, rows):
    name_idx = next(
        (i for i, h in enumerate(headers)
         if any(k in h.lower() for k in ["name", "title", "naam", "bedrijf"])),
        0,
    )
    cat_idx = next(
        (i for i, h in enumerate(headers)
         if any(k in h.lower() for k in ["categ", "type", "soort"])),
        -1,
    )
    print(f"\n{'=' * 65}", flush=True)
    print(f"  {len(rows)} results scraped", flush=True)
    print(f"{'=' * 65}", flush=True)
    for i, cells in enumerate(rows):
        name = cells[name_idx].strip() if name_idx < len(cells) else ""
        cat  = cells[cat_idx].strip() if cat_idx >= 0 and cat_idx < len(cells) else "?"
        print(f"  {i:3d}: {name[:45]:<45} | {cat}", flush=True)
    print(f"{'=' * 65}", flush=True)

def remove_rows(popup, indices):
    for idx in sorted(indices, reverse=True):
        popup.evaluate(f"""() => {{
            const container = document.querySelector('#hot');
            const hot = container && container.__hotInstance;
            if (hot) hot.alter('remove_row', {idx});
            else console.warn('Handsontable instance not found');
        }}""")
        popup.wait_for_timeout(100)

def wait_for_download(popup, dest_dir):
    """Use Playwright's download interceptor — works in persistent context."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    print("Downloading CSV...", flush=True)
    with popup.expect_download(timeout=30000) as dl_info:
        popup.click("#csv")
    download = dl_info.value
    dest = dest_dir / f"{int(time.time())}_{download.suggested_filename}"
    download.save_as(str(dest))
    return dest

def await_removal_response(timeout=300):
    """
    Save table JSON, print [TABLE_READY], then wait up to `timeout` seconds
    for REMOVAL_RESP file. Returns the raw indices string (e.g. "2,15,33" or "").
    """
    REMOVAL_RESP.unlink(missing_ok=True)
    print(f"\n[TABLE_READY] Table saved to {PENDING_TABLE}", flush=True)
    print(f"Write removal indices to: {REMOVAL_RESP}", flush=True)
    print(f'  e.g.: echo "2,15,33" > "{REMOVAL_RESP}"', flush=True)
    print(f'  keep all: echo "none" > "{REMOVAL_RESP}"', flush=True)
    print(f"Waiting up to {timeout}s...", flush=True)

    start = time.time()
    while not REMOVAL_RESP.exists():
        if time.time() - start > timeout:
            print("Timeout — keeping all rows.", flush=True)
            return ""
        time.sleep(0.5)

    raw = REMOVAL_RESP.read_text(encoding="utf-8").strip()
    REMOVAL_RESP.unlink(missing_ok=True)
    return "" if raw.lower() in ("none", "") else raw

def scrape(niche, area):
    ext_path  = get_ext_path()
    query     = quote_plus(f"{niche} {area}")
    url       = f"https://www.google.com/maps/search/{query}"
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            str(PROFILE_DIR),
            headless=False,
            args=[
                f"--disable-extensions-except={ext_path}",
                f"--load-extension={ext_path}",
            ],
        )

        page = ctx.new_page()
        print(f"\nOpening Google Maps: {niche} + {area}", flush=True)
        page.goto(url, wait_until="domcontentloaded")

        for label in ["Alles accepteren", "Accept all"]:
            try:
                page.click(f'button:has-text("{label}")', timeout=3000)
                break
            except Exception:
                pass

        print("Scrolling results to bottom — please wait...", flush=True)
        scroll_to_bottom(page)

        count = page.locator('[role="article"]').count()
        print(f"Results loaded: {count} businesses visible", flush=True)

        print("Opening Instant Data Scraper...", flush=True)
        popup = open_popup(ctx, page)

        if not popup:
            print("\nFailed to open extension popup. Exiting.", flush=True)
            ctx.close()
            sys.exit(1)

        headers, rows = extract_table(popup)

        if not rows:
            print("No rows extracted from extension table. Exiting.", flush=True)
            ctx.close()
            sys.exit(1)

        PENDING_TABLE.parent.mkdir(parents=True, exist_ok=True)
        with open(PENDING_TABLE, "w", encoding="utf-8") as f:
            json.dump({"headers": headers, "rows": rows}, f, ensure_ascii=False, indent=2)

        print_table_summary(headers, rows)

        raw = await_removal_response()

        if raw:
            indices = [int(p.strip()) for p in raw.split(",") if p.strip().isdigit()]
            if indices:
                remove_rows(popup, indices)
                print(f"Removed {len(indices)} rows.", flush=True)
                popup.wait_for_timeout(500)

        dest = wait_for_download(popup, Path("data/raw"))
        print(f"Saved to: {dest}", flush=True)
        ctx.close()

    return str(dest)

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--niche", required=True)
    ap.add_argument("--area",  required=True)
    args = ap.parse_args()
    scrape(args.niche, args.area)
