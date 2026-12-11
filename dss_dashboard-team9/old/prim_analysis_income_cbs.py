




import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from old.lists import income_cols

#reading in the .csv file from the year 2024
income_data = pd.read_csv("./data/income_data/income_dataincome_2024.csv", dtype = str)

print(income_data)
#for obj in osmium.FileProcessor('data/utrecht.pbf'):
#    print(obj)


#store the columns in a list for iteration later
incomecols = income_data.columns.to_list()
print(incomecols)

#filter the data

#filter first for Utrecht contained in "Gemeentenaam_1" - columns
income_data_utrecht = income_data[income_data["Gemeentenaam_1"].str.contains('Utrecht')]

#filter for buurt entries
income_data_utrecht_buurt = income_data_utrecht[income_data_utrecht["SoortRegio_2"].str.contains("Buurt")]
#filter for relevant columns to make the dataframe easier to work with
income_data_utrecht_buurt = income_data_utrecht_buurt[income_cols]

#descriptive statistics BEFORE imputation
mean_income = np.mean(income_data_utrecht_buurt["GemiddeldInkomenPerInwoner_78"].astype(float))
variance_income = np.var(income_data_utrecht_buurt["GemiddeldInkomenPerInwoner_78"].astype(float))
std_income = np.std(income_data_utrecht_buurt["GemiddeldInkomenPerInwoner_78"].astype(float))
print("Mean, variance and std of income data BEFORE imputation: ", mean_income, variance_income, std_income)
print("Values mean-income-column before imputation: ", income_data_utrecht_buurt["GemiddeldInkomenPerInwoner_78"].to_list())


#Fill NA/NaN values by propagating the last valid observation to next valid. 
#Means the first value might still be NaN so we correct manually if that is the case
income_data_utrecht_buurt["GemiddeldInkomenPerInwoner_78"] = income_data_utrecht_buurt["GemiddeldInkomenPerInwoner_78"].ffill()
print("\nValues mean-income-columns AFTER imputation: ", income_data_utrecht_buurt["GemiddeldInkomenPerInwoner_78"].to_list())

#creating new indx for the dataframe to acces entriew

income_data_utrecht_buurt = income_data_utrecht_buurt.reset_index(drop = True)
new_index = np.linspace(0,143,144)
income_data_utrecht_buurt = income_data_utrecht_buurt.set_index(new_index) 

#last value is still Nan. Manual correction by imputing the value before the last value
income_data_utrecht_buurt["GemiddeldInkomenPerInwoner_78"] = income_data_utrecht_buurt["GemiddeldInkomenPerInwoner_78"].astype(float)
income_data_utrecht_buurt.iloc[0, 4] = 52.0

print(income_data_utrecht_buurt["GemiddeldInkomenPerInwoner_78"])

#sort for plotting
income_data_utrecht_buurt = income_data_utrecht_buurt.sort_values(by=["GemiddeldInkomenPerInwoner_78"])

#extract values for X and Y axis
Y = income_data_utrecht_buurt["GemiddeldInkomenPerInwoner_78"].astype(float)
X = income_data_utrecht_buurt["WijkenEnBuurten"]

#descriptive statistics after imputation
mean_income_AFTER = np.mean(Y)
variance_income_AFTER = np.var(Y)
std_income_AFTER = np.std(Y)
print("Mean, variance and std of income data (AFTER imputation): ", mean_income_AFTER, variance_income_AFTER, std_income_AFTER)


'''
#barplot
fig, ax = plt.subplots(layout = "constrained")
ax.tick_params(axis="x", which="major", labelsize=1)
plt.bar(X,Y)
plt.savefig("./output/plots/barplot_buurt_utrecht.png")
plt.show()
plt.close()
'''


#histogram

fig, ax = plt.subplots(figsize = (10, 8), tight_layout = True)

ax.hist(Y, bins = 15)

ax.set(xlim=(15, 80), xticks=np.arange(0, 80, 5),
       ylim=(0, 30), yticks=np.linspace(0, 30, 5))

ax.set_title("Histogram Income per Buurt")
ax.set_xlabel("Income 1000€")
ax.set_ylabel("Amount of Buurt in Bin")
plt.savefig("./output/plots/histogram_buurt_utrecht.png")
plt.show()

plt.close()


print("Script finished!")