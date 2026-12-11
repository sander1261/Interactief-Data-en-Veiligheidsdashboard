import os

import cbsodata as cbs
import pandas as pd

dir_path = os.path.dirname("./data/income_data/")

#the ids where provided by claude ai
tables = {2014:"82931NED", 2016:"83487NED", 2017:"83765NED", 2018:"84286NED",
          2019:"84583NED", 2020:"84799NED", 2021:"85039NED", 2022:"85318NED",
          2023:"85618NED", 2024:"85984NED", 2025:"86165NED"}

for year, tid in tables.items():
    print(f"Retrieving dataset for year: {year}")
    df = pd.DataFrame(cbs.get_data(tid))
    df["year"] = year
    df.to_csv(dir_path + f"income_{year}.csv")


print("Script finished!")