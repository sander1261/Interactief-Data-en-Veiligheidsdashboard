from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

INPUT_DIR = Path("./data/")
PROCESSED_DATA = Path("./output/")
CRIME_FILE = PROCESSED_DATA / "data/crime/crime_by_type_monthly_long_utrecht_2021_2025.csv"
DEFAULT_GPKG = INPUT_DIR / "wijkenbuurten_2025.gpkg"

st.set_page_config(page_title='Utrecht Crime Dashboard', layout="wide")
st.title("Utrecht Public Safety & Socioeconomic Dashboard")
st.markdown('Interactive analysis of spatial and temporal crime data in the municipality of Utrecht.')

#load datasets
@st.cache_data
def load_monthly_crime_data():
    df = pd.read_csv(CRIME_FILE)
    df['Month'] = pd.to_datetime(df['Month'], format='%Y-%m')
    df['RegisteredCrimes'] = df['RegisteredCrimes'].fillna(0) #this should be done pre-processing, then this can be removed
    return df

@st.cache_data
def load_income_data():
    #clean the income data to merge later
    df_income = pd.read_csv("./output/data/income/income_timeseries_wo_NA.csv")
    income_long=df_income.melt(id_vars=['WijkenEnBuurten'], var_name='Year', value_name="AverageIncome")
    income_long.rename(columns={'WijkenEnBuurten': 'Buurtnaam'}, inplace=True)
    income_long['Year'] = income_long['Year'].astype(int)
    return income_long

df_monthly = load_monthly_crime_data()
df_income_long =load_income_data()
