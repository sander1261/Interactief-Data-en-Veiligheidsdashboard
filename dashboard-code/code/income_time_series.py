
import glob
import os
import re
from functools import reduce

import pandas as pd

input_path = "./data/income_data_api/"
output_path = "./output/data/income"

if not os.path.exists(output_path):
    os.makedirs(output_path)


municipality_column = "Gemeentenaam_1"
buurt_column = "SoortRegio_2"

csv_files = glob.glob(os.path.join(input_path, "*.csv"))

filtered_dfs = {}
merged_dfs = []

for f in csv_files:
    
    df = pd.read_csv(f)
    cols = [col for col in df.columns if "Inkomen" in col]
    cols.append("WijkenEnBuurten")
    #print(cols)
    df[municipality_column] = df[municipality_column].str.strip()
    df_filtered_Utrecht = df[df[municipality_column] == "Utrecht"]
    df_filtered_Utrecht[buurt_column] = df_filtered_Utrecht[buurt_column].str.strip()
    df_filtered_Buurt = df_filtered_Utrecht[df_filtered_Utrecht[buurt_column] == "Buurt"]
    df_filtered_income = df_filtered_Buurt[cols]
    final_income_columns = [col for col in df_filtered_income if "GemiddeldInkomenPerInwoner" in col]
    year = re.findall(r"\d{4}", os.path.basename(f))[0]
    
    final_income_column = str(final_income_columns[0])
    final_columns = final_income_columns.copy()
    final_columns.append("WijkenEnBuurten")

    df_filtered_income = df_filtered_income[final_columns]
    df_filtered_income = df_filtered_income.rename(columns = {final_income_column: year})
    df_filtered_income = df_filtered_income.reset_index(drop = True)
    df_filtered_income[year] = pd.to_numeric(df_filtered_income[year], errors="coerce")
    df_filtered_income = df_filtered_income.sort_values(by=year)
    merged_dfs.append(df_filtered_income)


#merge the dataframes from the list to one
df_merged = reduce(
    lambda left, right: left.merge(right, how="outer", on="WijkenEnBuurten"),
    merged_dfs,
)

df_merged = df_merged.set_index("WijkenEnBuurten").sort_index(axis=1)
df_merged = df_merged.ffill(axis=1).bfill(axis=1)
df_merged.to_csv("./output/data/income/income_timeseries_w_NA.csv")

df_merged_wo_na = df_merged.dropna(how="all")
df_merged_wo_na.to_csv("./output/data/income/income_timeseries_wo_NA.csv")

print("Script finished!")
