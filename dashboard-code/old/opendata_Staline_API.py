
import os
#import time

import cbsodata as cbs
import pandas as pd

dir_path = os.path.dirname(os.path.realpath(__file__))


'''
with cbs.catalog('dataderden.cbs.nl'):
    # list tables
    table_list = cbs.get_table_list()
'''
table_list = cbs.get_table_list()
#print(table_list)

table_pd = pd.DataFrame(table_list)
titles = pd.Series(table_pd["Title"])
#print(titles)

potential_keywords_crime = ["misdrijven", 
"misdaad", 
"misdrifj", 
"delict", 
"misdraging", 
"overtreding", 
"schandaad", 
"vergrijp", 
"wandaad", 
"wangedrag", 
"criminaliteit", 
"wetsovertreding", 
"zwaar misdrifj"
]

crimeIn_cbs = titles[titles.str.contains('|'.join(potential_keywords_crime))]
print(crimeIn_cbs)

potential_keywords_income = [
    "inkomen",
    "inkomsten",
    "opbrengst",
    "baten",
    "netto-opbrengsten",
    "beperkt inkomen",
    "gezinsinkomen",
    "familie-inkomen"
]
incomeIn_cbs = titles[titles.str.contains('|'.join(potential_keywords_income))]
print(incomeIn_cbs)

combined_titles = pd.concat([crimeIn_cbs, incomeIn_cbs], ignore_index = True)

filtered_df = table_pd[table_pd["Title"].isin(combined_titles)]
print(filtered_df)


api_urls = filtered_df[["Title", "Identifier", "ApiUrl"]]
api_urls.to_csv("api_urls.csv")

dfs = []

'''
for identifier, title in zip(api_urls["Identifier"], api_urls["Title"]):
    if f"{title}_{identifier}.csv" in dir_path:
        continue
    else:
        print(f"Retrieving Identifier: {identifier}")
        df = pd.DataFrame(cbs.get_data(identifier))
        df.to_csv(f"{title}_{identifier}.csv")
'''

filtered_income_df = table_pd[table_pd["Title"].isin(incomeIn_cbs)]
print(filtered_income_df)


api_urls_income = filtered_income_df[["Title", "Identifier", "ApiUrl"]]
api_urls_income.to_csv("./data/income_data/api_urls_income.csv")
print("Filtered income dataframe saved successfully!")

print("Finished!")