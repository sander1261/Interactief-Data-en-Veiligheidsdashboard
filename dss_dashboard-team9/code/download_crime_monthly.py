import os
from pathlib import Path

import pandas as pd
import requests



BASE_DIR = Path(__file__).resolve().parents[1]
OUTPUT_DIR = BASE_DIR / "data" / "crime_data"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_FILE = OUTPUT_DIR / "crime_utrecht_buurten_monthly_2021_2025.csv"

TABLE_ID = "47022NED"
BASE_URL = f"https://dataderden.cbs.nl/ODataFeed/OData/{TABLE_ID}/TypedDataSet"

# Utrecht municipality buurt codes start with BU0344.
# YYYYMMNN 
odata_filter = (
    "startswith(WijkenEnBuurten,'BU0344') "
    "and Perioden ge '2021MM01'"
)

params = {
    "$filter": odata_filter,
    "$format": "json",
}

session = requests.Session()
url = BASE_URL
rows = []

print(f"Downloading monthly crime data from CBS table {TABLE_ID}...")
while url:
    response = session.get(url, params=params if url == BASE_URL else None, timeout=90)
    response.raise_for_status()
    payload = response.json()

    batch = payload.get("value", [])
    rows.extend(batch)
    print(f"Retrieved {len(batch):,} rows (total {len(rows):,})")

    url = payload.get("@odata.nextLink") or payload.get("odata.nextLink")
    if not url and isinstance(payload.get("d"), dict):
        url = payload["d"].get("__next")
    params = None

if not rows:
    raise RuntimeError(
        "CBS returned no rows. Check the table, period labels, or OData filter. "
        "Open the table metadata to confirm the period codes."
    )

df = pd.DataFrame(rows)

required = {"WijkenEnBuurten", "SoortMisdrijf", "Perioden"}
missing = required - set(df.columns)
if missing:
    raise ValueError(
        f"The monthly table response is missing expected columns: {sorted(missing)}. "
        f"Returned columns: {list(df.columns)}"
    )

df["WijkenEnBuurten"] = df["WijkenEnBuurten"].astype(str).str.strip()
df["Perioden"] = df["Perioden"].astype(str).str.strip()

df = df[df["WijkenEnBuurten"].str.startswith("BU0344", na=False)].copy()
df = df[df["Perioden"].str.match(r"^(19|20)\d{2}MM(0[1-9]|1[0-2])$", na=False)].copy()


if df.empty:
    raise RuntimeError(
        "Rows were downloaded, but none matched the expected monthly period format "
        "YYYYMMNN (e.g. 2021MM01). Inspect the Perioden values in the downloaded response."
    )

df.to_csv(OUTPUT_FILE, index=False)
print(f"\nSaved {len(df):,} rows to:\n{OUTPUT_FILE}")
print(f"Neighbourhood codes: {df['WijkenEnBuurten'].nunique():,}")
print(f"Period range: {df['Perioden'].min()} to {df['Perioden'].max()}")
print("Period examples:", sorted(df["Perioden"].unique())[:3])
