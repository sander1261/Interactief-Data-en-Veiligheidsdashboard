import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

income_data = pd.read_csv("./data/income_data/Utrecht-buurt-inocme-timeSeries.csv", sep = ";",index_col=False, decimal = ",")

print(income_data.columns)
print(income_data["Waarde"].head(20))

unique_indicators = set(income_data["Tegel"])
print("Unique indicators that measure income in the dataframe: ",unique_indicators)

income_data_filtered = income_data.copy()
income_data_filtered = income_data_filtered[income_data_filtered['Tegel'].str.contains('Inkomen: gemiddeld besteedbaar inkomen')]



income_data.groupby(by = ["Periode"])
[income_data.get_group(x) for x in income_data.groups]

print(sum(income_data["Waarde"].isna()))

income_data["Waarde"] = income_data["Waarde"].fillna(value = 0)
print(sum(income_data["Waarde"].isna()))

#there is also ., - and ? as entries
strange_entries = [",", ".",  "-", "?"]

for value in strange_entries:
    income_data["Waarde"]  = income_data["Waarde"].replace([value], np.nan)


income_data = income_data.stack().str.replace(',','.').unstack()
income_data["Waarde"] = income_data["Waarde"].astype(float)
print(income_data["Waarde"].head(10))


##########################
#PLOTTING################
#########################

x_labels_time = [2022, 2023, 2024]
income_data.groupby(by = "wijk of subwijk / dimensie")

income_heights = pd.DataFrame(income_data["Waarde"])

fig, ax = plt.subplots(layout = "constrained")
res = ax.grouped_bar(income_heights, tick_labels=income_data["wijk of subwijk / dimensie"], group_spacing=1)

for container in res.bar_containers:
    ax.bar_label(container, padding=3)

ax.set_ylabel("Income Thousand €")
ax.set_title("Income buurt Utrecht")

#plt.show()

print("Primary analysis of income data for Utrecht-Bruut finished!")