
import os
import xml.etree.ElementTree as ET

import pandas as pd
import requests

data_path = "./data/crime_data"

if not os.path.exists(data_path):
    os.makedirs(data_path)

url = "https://dataderden.cbs.nl/ODataFeed/OData/47018NED/SoortMisdrijf"

response = requests.get(url, timeout=60)
response.raise_for_status()

root = ET.fromstring(response.content)

ns = {
    "atom": "http://www.w3.org/2005/Atom",
    "m": "http://schemas.microsoft.com/ado/2007/08/dataservices/metadata",
    "d": "http://schemas.microsoft.com/ado/2007/08/dataservices",
}

rows = []

for entry in root.findall("atom:entry", ns):
    properties = entry.find(".//m:properties", ns)

    if properties is None:
        continue

    code = properties.findtext("d:Key", default="", namespaces=ns).strip()
    title = properties.findtext("d:Title", default="", namespaces=ns).strip()
    description = properties.findtext(
        "d:Description", default="", namespaces=ns
    )

    rows.append({
        "SoortMisdrijf": code,
        "CrimeType": title,
        "Description": description,
    })

lookup = pd.DataFrame(rows).drop_duplicates(subset="SoortMisdrijf")
lookup = lookup.sort_values("SoortMisdrijf")

output_path = "./data/crime_data/crime_type_lookup.csv"
lookup.to_csv(output_path, index=False)

print("Crime types retrieved:", len(lookup))
print(lookup[["SoortMisdrijf", "CrimeType"]].to_string(index=False))
print("\nSaved to:", output_path)
