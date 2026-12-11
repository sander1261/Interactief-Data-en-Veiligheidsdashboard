


import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

#Replace these column names with the relevant columns from your selected CBS crime table
crime_cols = [
    "ID",
    "WijkenEnBuurten",
    "GeregistreerdeMisdrijven_1"
]

#reading in the .csv file from the year 2024
crime_data = pd.read_csv("./data/crime_data/crime_data_2024.csv", dtype = str)

print(crime_data)
#for obj in osmium.FileProcessor('data/utrecht.pbf'):
#    print(obj)


#store the columns in a list for iteration later
crimecols = crime_data.columns.to_list()
print(crimecols)

#filter the data

#filter first for Utrecht contained in "Gemeentenaam_1" - columns
crime_data_utrecht = crime_data[crime_data["Gemeentenaam_1"].str.contains('Utrecht', na=False)]

#filter for buurt entries
crime_data_utrecht_buurt = crime_data_utrecht[crime_data_utrecht["SoortRegio_2"].str.contains("Buurt", na=False)]
#filter for relevant columns to make the dataframe easier to work with
crime_data_utrecht_buurt = crime_data_utrecht_buurt[crime_cols]

#descriptive statistics BEFORE imputation
mean_crime = np.mean(pd.to_numeric(crime_data_utrecht_buurt["GeregistreerdeMisdrijven_1"], errors="coerce"))
variance_crime = np.var(pd.to_numeric(crime_data_utrecht_buurt["GeregistreerdeMisdrijven_1"], errors="coerce"))
std_crime = np.std(pd.to_numeric(crime_data_utrecht_buurt["GeregistreerdeMisdrijven_1"], errors="coerce"))
print("Mean, variance and std of crime data BEFORE imputation: ", mean_crime, variance_crime, std_crime)
print("Values crime-column before imputation: ", crime_data_utrecht_buurt["GeregistreerdeMisdrijven_1"].to_list())


#Convert the crime values to numeric; non-numeric/missing entries become NaN
crime_data_utrecht_buurt["GeregistreerdeMisdrijven_1"] = pd.to_numeric(
    crime_data_utrecht_buurt["GeregistreerdeMisdrijven_1"], errors="coerce"
)

#Do not forward-fill missing crime values: a missing crime count does not mean the same as the previous neighbourhood
print("\nValues crime-column AFTER cleaning: ", crime_data_utrecht_buurt["GeregistreerdeMisdrijven_1"].to_list())

#creating new indx for the dataframe to acces entriew
crime_data_utrecht_buurt = crime_data_utrecht_buurt.reset_index(drop = True)

#sort for plotting; missing values are excluded from the descriptive analysis and histogram
crime_data_utrecht_buurt = crime_data_utrecht_buurt.dropna(subset=["GeregistreerdeMisdrijven_1"])
crime_data_utrecht_buurt = crime_data_utrecht_buurt.sort_values(by=["GeregistreerdeMisdrijven_1"])

#extract values for X and Y axis
Y = crime_data_utrecht_buurt["GeregistreerdeMisdrijven_1"].astype(float)
X = crime_data_utrecht_buurt["WijkenEnBuurten"]

#descriptive statistics after cleaning
mean_crime_AFTER = np.mean(Y)
variance_crime_AFTER = np.var(Y)
std_crime_AFTER = np.std(Y)
print("Mean, variance and std of crime data (AFTER cleaning): ", mean_crime_AFTER, variance_crime_AFTER, std_crime_AFTER)


'''
#barplot
fig, ax = plt.subplots(layout = "constrained")
ax.tick_params(axis="x", which="major", labelsize=1)
plt.bar(X,Y)
plt.savefig("./output/plots/barplot_buurt_utrecht_crime.png")
plt.show()
plt.close()
'''


#histogram

fig, ax = plt.subplots(figsize = (10, 8), tight_layout = True)

ax.hist(Y, bins = 15)

ax.set_title("Histogram Recorded Crime per Buurt")
ax.set_xlabel("Recorded crime (number of crimes)")
ax.set_ylabel("Amount of Buurt in Bin")
plt.savefig("./output/plots/histogram_buurt_utrecht_crime.png")
plt.show()

plt.close()


print("Script finished!")
