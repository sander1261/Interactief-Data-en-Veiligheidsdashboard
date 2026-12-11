
import os

import cbsodata
import pandas as pd

directory = "./data/income_data_api"

if not(os.path.exists(directory) and os.path.isdir(directory)):
    os.makedirs(directory)


tables = cbsodata.get_table_list()
tables_pd = pd.DataFrame(tables)
tables_cernzif = tables_pd[tables_pd["Title"].str.contains("Kerncijfers wijken en buurten")]


years_list = ["2021","2022","2023","2024", "2025"]

for year in years_list:
    row = tables_cernzif[tables_cernzif["Title"].str.contains(year)]
    table_id = row["Identifier"].iloc[0]
    df = pd.DataFrame(
        cbsodata.get_data(table_id, filters="Gemeentenaam_1 eq 'Utrecht'"))    
    df.to_csv(f"./data/income_data_api/income_data_{year}.csv")
    print(f"Dataframe for the year {year} successfully saved")

print("Script finished!")