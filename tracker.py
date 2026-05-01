import json, datetime
from pathlib import Path

TRACKING_DIR = Path("data/tracking")

def load(province, niche):
    path = TRACKING_DIR / f"{province}_{niche}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"areas": []}

def record(province, niche, area, lead_count):
    TRACKING_DIR.mkdir(parents=True, exist_ok=True)
    path = TRACKING_DIR / f"{province}_{niche}.json"
    data = load(province, niche)
    data["areas"].append({
        "name": area,
        "scraped_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "lead_count": lead_count,
    })
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

def get_scraped_areas(province, niche):
    return [e["name"] for e in load(province, niche)["areas"]]
