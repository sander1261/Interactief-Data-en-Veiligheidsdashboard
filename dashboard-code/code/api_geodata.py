

import os
import pathlib

import requests

data_path = "./data"

if not os.path.exists(data_path):
    os.makedirs(data_path)

url = "https://service.pdok.nl/cbs/wijkenbuurten/2025/atom/downloads/wijkenbuurten_2025.gpkg"

p = pathlib.Path("./data/wijkenbuurten_2025.gpkg")

if not p.exists():
    with requests.get(url, stream=True) as r:
        r.raise_for_status()
        with open(p, "wb") as f:
            f.writelines(r.iter_content(1 << 20))

 
print("Geodata successfully scraped!")