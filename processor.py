import argparse, re
import pandas as pd
from pathlib import Path

FIELD_MAP = {
    "name":         ["name", "title", "business", "bedrijf", "naam"],
    "address":      ["address", "adres", "locatie", "full address"],
    "phone":        ["phone", "telefoon", "tel", "mobiel"],
    "website":      ["website", "url", "web", "site"],
    "rating":       ["rating", "score", "beoordeling", "ster"],
    "review_count": ["review", "reviews", "beoordelingen", "reviewcount", "number of review"],
}

def map_columns(df):
    rename = {}
    mapped = set()
    for canonical, patterns in FIELD_MAP.items():
        for col in df.columns:
            if col in mapped:
                continue
            if any(p in col.lower() for p in patterns):
                rename[col] = canonical
                mapped.add(col)
                break
    return df.rename(columns=rename)

def detect_columns(df):
    """Fallback: detect key fields by value patterns when name-based mapping produced nothing."""
    needed = [f for f in ["name", "review_count", "rating", "phone", "website", "address"]
              if f not in df.columns]
    if not needed:
        return df

    rename = {}
    used = set()

    for col in df.columns:
        if col in used:
            continue
        sample = df[col].dropna().astype(str)
        sample = sample[sample.str.strip().ne("")]
        if len(sample) < 3:
            continue

        if "review_count" in needed and col not in used:
            # values like "(16)", "8", "1 234" — parenthesised or plain small integers
            if sample.str.match(r"^\(?\d{1,6}\)?$").mean() > 0.4:
                rename[col] = "review_count"
                needed.remove("review_count")
                used.add(col)
                continue

        if "rating" in needed and col not in used:
            # values like "4,6" or "4.6" — single decimal, range 1–5
            if sample.str.match(r"^[1-5][,.]\d$").mean() > 0.4:
                rename[col] = "rating"
                needed.remove("rating")
                used.add(col)
                continue

        if "phone" in needed and col not in used:
            # Dutch landline / mobile patterns
            if sample.str.match(r"^(0\d[\s\-]?\d{7,8}|06[\s\-]?\d{8})$").mean() > 0.3:
                rename[col] = "phone"
                needed.remove("phone")
                used.add(col)
                continue

        if "website" in needed and col not in used:
            # actual http(s) URLs but not google.com/maps (those are place links)
            is_url = sample.str.match(r"^https?://")
            not_maps = ~sample.str.contains("google.com/maps", na=False)
            if (is_url & not_maps).mean() > 0.3:
                rename[col] = "website"
                needed.remove("website")
                used.add(col)
                continue

        if "name" in needed and col not in used:
            # Business names: medium-length, highly unique, not URLs/phones/numbers
            not_url = ~sample.str.match(r"^https?://")
            not_num = ~sample.str.match(r"^[\d\s\(\)\-\.,]+$")
            not_short = sample.str.len().gt(3)
            not_long = sample.str.len().lt(100)
            uniqueness = sample.nunique() / max(len(sample), 1)
            if (not_url & not_num & not_short & not_long).mean() > 0.7 and uniqueness > 0.5:
                rename[col] = "name"
                needed.remove("name")
                used.add(col)
                continue

        if "address" in needed and col not in used:
            # Dutch addresses often contain digits mixed with words
            has_digit = sample.str.contains(r"\d", na=False)
            has_alpha = sample.str.contains(r"[A-Za-z]", na=False)
            not_url = ~sample.str.match(r"^https?://")
            not_phone = ~sample.str.match(r"^0\d[\s\-]?\d{7,8}$")
            if (has_digit & has_alpha & not_url & not_phone).mean() > 0.4:
                rename[col] = "address"
                needed.remove("address")
                used.add(col)
                continue

    if rename:
        print(f"  Value-detected columns: {rename}", flush=True)

    return df.rename(columns=rename)

def normalize(val):
    return re.sub(r"\s+", " ", str(val).lower().strip())

def extract_number(val):
    match = re.search(r"[\d.,]+", str(val))
    if not match:
        return 0
    return int(re.sub(r"[.,]", "", match.group()))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--province", required=True)
    ap.add_argument("--niche",    required=True)
    args = ap.parse_args()

    slug     = f"{args.province}_{args.niche}"
    raw_dir  = Path("data/raw")
    out_path = Path("data/output") / f"{slug}.csv"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    raw_files = sorted(raw_dir.glob("*.csv"), key=lambda f: f.stat().st_mtime)
    if not raw_files:
        print("No raw CSVs found in data/raw/")
        return 0

    frames = []
    for f in raw_files:
        try:
            df = detect_columns(map_columns(pd.read_csv(f, encoding="utf-8-sig")))
            frames.append(df)
            print(f"  Read: {f.name} ({len(df)} rows)")
        except Exception as e:
            print(f"  Warning: could not read {f.name}: {e}")

    if not frames:
        print("No valid CSVs could be read.")
        return 0

    new_data = pd.concat(frames, ignore_index=True)

    # Drop rows with no name (blank header/spacer rows from the extension)
    if "name" in new_data.columns:
        new_data = new_data[new_data["name"].notna() & new_data["name"].astype(str).str.strip().ne("")]

    if out_path.exists():
        existing = detect_columns(map_columns(pd.read_csv(out_path, encoding="utf-8-sig")))
        combined = pd.concat([existing, new_data], ignore_index=True)
    else:
        combined = new_data

    # Deduplicate
    if "name" in combined.columns and "address" in combined.columns:
        combined["_key"] = combined["name"].apply(normalize) + "||" + combined["address"].apply(normalize)
    elif "name" in combined.columns:
        combined["_key"] = combined["name"].apply(normalize)
    else:
        combined["_key"] = combined.apply(lambda r: normalize(str(r.values)), axis=1)

    before_dedup = len(combined)
    combined = combined.drop_duplicates(subset="_key", keep="first").drop(columns="_key")
    dupes_removed = before_dedup - len(combined)

    # Sort by review count ascending
    if "review_count" in combined.columns:
        combined["review_count"] = combined["review_count"].apply(extract_number)
        combined = combined.sort_values("review_count", ascending=True)

    combined = combined.reset_index(drop=True)
    combined.to_csv(out_path, index=False, encoding="utf-8-sig")

    total = len(combined)
    new_count = len(new_data)
    print(f"\nProcessed: +{new_count} new  |  -{dupes_removed} dupes  |  {total} total unique leads")
    print(f"Saved: {out_path}")

    archive = raw_dir / "processed"
    archive.mkdir(exist_ok=True)
    for f in raw_files:
        f.rename(archive / f.name)
    print(f"Archived {len(raw_files)} raw file(s) to data/raw/processed/")

    return total

if __name__ == "__main__":
    main()
