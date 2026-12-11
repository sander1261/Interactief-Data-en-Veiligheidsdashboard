import re
from pathlib import Path

import pandas as pd
import requests
from crime_translation import CRIME_TYPE_EN

path = Path(__file__).resolve().parents[1]
input_file = path / "data" / "crime_data" / "crime_utrecht_buurten_monthly_2021_2025.csv"
lookup_file = path / "data" / "crime_data" / "crime_type_lookup.csv"
output_path = path / "output" / "data" / "crime"

output_path.mkdir(parents=True, exist_ok=True)

long_output = output_path / "crime_by_type_monthly_long_utrecht_2021_2025.csv"
wide_output = output_path / "crime_type_monthly_timeseries_utrecht_2021_2025.csv"

buurt_lookup_url = "https://datasets.cbs.nl/odata/v1/CBS/85984NED/WijkenEnBuurtenCodes"


# converting the CBS month code to YYYY-MM
def get_month(period):
    period = str(period).strip()
    match = re.search(r"((?:19|20)\d{2})MM(0[1-9]|1[0-2])", period)
    if match:
        return match.group(1) + "-" + match.group(2)
    return None


crime = pd.read_csv(input_file, dtype={"WijkenEnBuurten": str, "SoortMisdrijf": str})
crime["SoortMisdrijf"] = crime["SoortMisdrijf"].str.strip()
count_cols = [col for col in crime.columns if col.startswith("GeregistreerdeMisdrijven")]
count_col = "GeregistreerdeMisdrijven_1" if "GeregistreerdeMisdrijven_1" in count_cols else count_cols[0]

crime["Month"] = crime["Perioden"].apply(get_month)
crime = crime[crime["Month"].notna()]
crime["Year"] = crime["Month"].str[:4].astype(int)
crime["RegisteredCrimes"] = pd.to_numeric(crime[count_col], errors="coerce")

first_month, last_month = crime["Month"].min(), crime["Month"].max()
print(f"Data covers {first_month} to {last_month}")

# keeping neighbourhoods in Utrecht and leave out the total crime category
crime = crime[crime["WijkenEnBuurten"].str.startswith("BU0344", na=False)]
crime = crime[crime["SoortMisdrijf"] != "0.0.0"]


# crime types
crime_lookup = pd.read_csv(lookup_file, dtype=str)
crime_lookup = crime_lookup[["SoortMisdrijf", "CrimeType"]].drop_duplicates()
crime_lookup["SoortMisdrijf"] = crime_lookup["SoortMisdrijf"].str.strip()
crime = crime.merge(crime_lookup, on="SoortMisdrijf", how="left")

crime["CrimeType"] = crime["SoortMisdrijf"].map(
    lambda code: f"{code} {CRIME_TYPE_EN[code]}" if code in CRIME_TYPE_EN else None
).fillna(crime["CrimeType"])

unmapped = sorted(set(crime["SoortMisdrijf"]) - set(CRIME_TYPE_EN))
if unmapped:
    print("Codes without translation (Dutch name kept):", unmapped)


# neighborhood names from lookup
response = requests.get(buurt_lookup_url, timeout=60)
response.raise_for_status()
buurt_lookup = pd.DataFrame(response.json()["value"])
buurt_lookup = buurt_lookup[["Identifier", "Title"]]
buurt_lookup = buurt_lookup.rename(columns={
    "Identifier": "WijkenEnBuurten",
    "Title": "Buurtnaam"
})
buurt_lookup["WijkenEnBuurten"] = buurt_lookup["WijkenEnBuurten"].astype(str)
buurt_lookup = buurt_lookup.drop_duplicates(subset="WijkenEnBuurten")

crime = crime.merge(buurt_lookup, on="WijkenEnBuurten", how="left")

# Saving monthly data long way
long = crime[
    ["WijkenEnBuurten", "Buurtnaam", "SoortMisdrijf", "CrimeType", "Month", "Year", "RegisteredCrimes"]
]
long = long.sort_values(["WijkenEnBuurten", "SoortMisdrijf", "Month"]).rename(columns = {"Buurtnaam" : "Neighbourhood Name"})
long.to_csv(long_output, index=False)

# wide version with one column for each month
month_cols = pd.period_range(first_month, last_month, freq="M").astype(str).tolist()

wide = long.pivot(
    index=["WijkenEnBuurten", "Neighbourhood Name", "SoortMisdrijf", "CrimeType"],
    columns="Month",
    values="RegisteredCrimes"
).reset_index()

wide.columns.name = None
wide = wide[["WijkenEnBuurten", "Neighbourhood Name", "SoortMisdrijf", "CrimeType"] + month_cols]
wide = wide.sort_values(["WijkenEnBuurten", "SoortMisdrijf"])
wide.to_csv(wide_output, index=False)

print("Script finished!")