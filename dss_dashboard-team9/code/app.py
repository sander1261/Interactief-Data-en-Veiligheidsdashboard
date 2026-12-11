import re
from pathlib import Path

import folium
import geopandas as gpd
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import requests
import statsmodels.api as sm
import statsmodels.formula.api as smf
import streamlit as st
from branca.colormap import linear
from scipy import stats
from streamlit_folium import st_folium

INPUT_DIR = Path("./data/")
PROCESSED_DATA = Path("./output/data/")
CRIME_FILE = PROCESSED_DATA / "crime/crime_by_type_monthly_long_utrecht_2021_2025.csv"
DEFAULT_GPKG = INPUT_DIR / "./wijkenbuurten_2025.gpkg"
INPUT_POPULATION = PROCESSED_DATA / "population" / "population_timeseries_wo_NA.csv"

LAT, LON = 52.0907, 5.1214   # Coordinates Utrecht

WMO = {
    0: "Clear", 1: "Mostly clear", 2: "Partly cloudy", 3: "Overcast",
    45: "Fog", 48: "Rime fog", 51: "Light drizzle", 53: "Drizzle", 55: "Heavy drizzle",
    61: "Light rain", 63: "Rain", 65: "Heavy rain", 71: "Light snow", 73: "Snow",
    75: "Heavy snow", 80: "Rain showers", 81: "Rain showers", 82: "Violent showers",
    95: "Thunderstorm", 96: "Thunderstorm + hail", 99: "Thunderstorm + hail",
}

#TODO: normalise the numbers (based on inhbaitants or people working there) to make comparing neighborhoods fairly possible
#TODO: also add wijken to the first 4 visualisations like the map does as well, currently we can only select buurten (subparts of wijken)

st.set_page_config(page_title='Utrecht Crime Dashboard', layout="wide")
st.title("Utrecht Public Safety & Socioeconomic Dashboard")
st.markdown('Interactive analysis of spatial and temporal crime data in the municipality of Utrecht.')

#loading the (static) datasets
#TODO: currently the data is static and put inside the folder, we need to automate it with an API to retrieve, pre-process the data and then cache it in here.
# api should be in the code already but needs to be integrated
@st.cache_data(show_spinner="Loading and cleaning monthly crime data…")
def load_monthly_crime_data(path):
    df = pd.read_csv(path, low_memory=False)
    required = {"WijkenEnBuurten", "Neighbourhood Name", "CrimeType", "Month", "RegisteredCrimes"}
    missing = required.difference(df.columns)
    if missing:
        raise ValueError(f"Crime CSV is missing required columns: {', '.join(sorted(missing))}")
    df['Month'] = pd.to_datetime(df['Month'], errors="coerce", format='%Y-%m')
    df['RegisteredCrimes'] = pd.to_numeric(df["RegisteredCrimes"], errors="coerce").fillna(0).clip(lower=0) # TODO: this should be done during pre-processing, then this can be removed
    df = df.dropna(subset=["Month", "Neighbourhood Name"])
    df["Year"] = df["Month"].dt.year
    df["MonthName"] = df["Month"].dt.strftime("%b")
    return df

@st.cache_data
def load_income_data():
    data_income = pd.read_csv("./output/data/income/income_timeseries_wo_NA.csv")
    income_long=data_income.melt(id_vars=['WijkenEnBuurten'], var_name='Year', value_name="AverageIncome")
    income_long.rename(columns={'WijkenEnBuurten': 'Neighbourhood Name'}, inplace=True) #TODO: should be made the same name in pre-processing
    income_long['Year'] = income_long['Year'].astype(int)
    return income_long


@st.cache_data(show_spinner="Reading neighborhood boundaries…")
def read_boundaries(file_bytes: bytes, layer: str | None = None) -> gpd.GeoDataFrame:
    import tempfile
    with tempfile.NamedTemporaryFile(suffix=".gpkg", delete=False) as tmp:
        tmp.write(file_bytes)
        temp_path = tmp.name
    try:
        layers = gpd.list_layers(temp_path)
        available = layers["name"].tolist()
        selected = layer if layer in available else None
        if selected is None:
            # Prefer neighborhood-scale layers by name; user may select a different layer below.
            selected = next((x for x in available if "buurt" in x.lower()), available[0] if available else None)
        if not selected:
            raise ValueError("No spatial layers were found in the GeoPackage.")
        return gpd.read_file(temp_path, layer=selected)
    finally:
        Path(temp_path).unlink(missing_ok=True)

@st.cache_data(ttl=600)
def get_current_weather(lat=LAT, lon=LON):
        r = requests.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": lat, "longitude": lon,
                "current": "temperature_2m,apparent_temperature,precipitation,wind_speed_10m,weather_code",
                "hourly": "temperature_2m,precipitation",
                "past_days": 2, "forecast_days": 2,
                "timezone": "Europe/Amsterdam",
            },
            timeout=10,
        )
        r.raise_for_status()
        return r.json()
    
@st.cache_data(ttl=86400)
def get_historical_daily(start, end, lat=LAT, lon=LON):
        r = requests.get(
            "https://archive-api.open-meteo.com/v1/archive",
            params={
                "latitude": lat, "longitude": lon,
                "start_date": start, "end_date": end,
                "daily": "temperature_2m_mean,precipitation_sum",
                "timezone": "Europe/Amsterdam",
            },
            timeout=30,
        )
        r.raise_for_status()
        d = pd.DataFrame(r.json()["daily"])
        d["time"] = pd.to_datetime(d["time"])
        return d
    
@st.cache_data(ttl=3600)
def get_forecast_daily(days=14, past_days=7, lat=LAT, lon=LON):
    r = requests.get(
        "https://api.open-meteo.com/v1/forecast",
        params={
            "latitude": lat, "longitude": lon,
            "daily": "temperature_2m_mean,temperature_2m_min,temperature_2m_max",
            "forecast_days": days,
            "past_days": past_days,
            "timezone": "Europe/Amsterdam",
        },
        timeout=10,
    )
    r.raise_for_status()
    d = pd.DataFrame(r.json()["daily"])
    d["time"] = pd.to_datetime(d["time"])
    return d

@st.cache_data(ttl=21600)
def get_seasonal_daily(days=45, lat=LAT, lon=LON):
    r = requests.get(
        "https://seasonal-api.open-meteo.com/v1/seasonal",
        params={
            "latitude": lat, "longitude": lon,
            "daily": "temperature_2m_mean",
            "forecast_days": days,
            "timezone": "Europe/Amsterdam",
        },
        timeout=15,
    )
    r.raise_for_status()
    d = pd.DataFrame(r.json()["daily"])
    d["time"] = pd.to_datetime(d["time"])
    # the seasonal API returns ensemble members, so average them
    cols = [c for c in d.columns if c.startswith("temperature_2m_mean")]
    return pd.DataFrame({"time": d["time"], "temperature_2m_mean": d[cols].mean(axis=1)})

#read in populationn data and transform to long dataframe
# read in population data and transform to long dataframe
population = pd.read_csv(INPUT_POPULATION).rename(columns={"WijkenEnBuurten": "Neighbourhood Name"})
year_cols = [c for c in population.columns if str(c).isdigit()]
population_long = population.melt(
    id_vars="Neighbourhood Name", value_vars=year_cols,
    var_name="Year", value_name="population",
)
population_long["Year"] = population_long["Year"].astype(int)
population_long["population"] = population_long["population"].astype(float)

def find_join_column(columns):
    cols = list(columns)
    # CBS boundary files commonly use lowercase buurtcode/Neighbourhood Name fields.
    for c in cols:
        normalized = c.lower().replace("_", "").replace(" ", "")
        if normalized in ("buurtcode", "buurtid"):
            return c
    for c in cols:
        normalized = c.lower().replace("_", "").replace(" ", "")
        if normalized in ("neighbourhood name", "Neighbourhood Nameame", "name", "naam"):
            return c
    return None

try:
    data_monthly = load_monthly_crime_data(str(CRIME_FILE))
except Exception as exc:
    st.error(f"Could not load the crime data: {exc}")
    st.stop()

data_income_long =load_income_data()

#sidebar code
st.sidebar.header('Dashboard filters')

#neighborhood and crime type selection
all_neighborhoods = sorted(data_monthly['Neighbourhood Name'].unique())
selected_buurten=st.sidebar.multiselect(
    "Select specific neighborhoods", 
    options=all_neighborhoods,
    help="Leave blank to view the aggregated total for the entire city and the top 10 neighborhoods by crime volume for most figures."
)

all_crimes = sorted(data_monthly['CrimeType'].dropna().astype(str).unique())
selected_crimes = st.sidebar.multiselect(
    'Select specific crime types', 
    options=all_crimes,
    help="Leave blank to include all reported crimes and the top 10 crime types by crime volume for most figures."
)

st.sidebar.divider()

#time toggle
timetype = st.sidebar.radio("Time Resolution", ["Yearly", "Monthly"])

min_year = int(data_monthly['Year'].min())
max_year = int(data_monthly['Year'].max())

# a year is only shown in yearly mode if all 12 months are available
months_per_year = data_monthly.groupby('Year')['Month'].nunique()
complete_years = sorted(months_per_year[months_per_year == 12].index.astype(int))

if timetype == "Yearly":
    if len(complete_years) < 2:
        st.sidebar.warning("Fewer than two complete years available, so the year range can't be selected.")
        st.stop()
    year_range = st.sidebar.slider(
        'Select Year Range', complete_years[0], complete_years[-1],
        (complete_years[0], complete_years[-1]),
    )
    data_filtered = data_monthly[(data_monthly['Year'] >= year_range[0]) & (data_monthly['Year'] <= year_range[1])]
    time_col = 'Year'
else:
    selected_year = st.sidebar.selectbox("Select a Specific Year", range(min_year, max_year + 1))
    data_filtered = data_monthly[data_monthly['Year'] == selected_year]
    time_col = 'Month'

if selected_buurten:
    data_filtered=data_filtered[data_filtered['Neighbourhood Name'].isin(selected_buurten)]

if selected_crimes:
    data_filtered = data_filtered[data_filtered['CrimeType'].isin(selected_crimes)]


filtered = data_filtered.rename(columns = {"WijkenEnBuurten" : "NeighbourhoodID"}) #TODO: Co-author A and i used different variable names for dataset so they need to be changed to the same later on and then this can be removed

#MAIN DASHBOARD CODE

#calculate percentagewise difference of current and previous timeframe (top metric)
data_copied = data_monthly.copy()
if selected_buurten:
    data_copied = data_copied[data_copied['Neighbourhood Name'].isin(selected_buurten)]
if selected_crimes:
    data_copied = data_copied[data_copied['CrimeType'].isin(selected_crimes)]

st.subheader("Summary Metrics")

# comparison metric with previous year/month
if timetype == "Yearly":
    target_year = year_range[1]
    current_value = data_copied[data_copied['Year'] == target_year]['RegisteredCrimes'].sum()
    prev_value = data_copied[data_copied['Year'] == target_year - 1]['RegisteredCrimes'].sum()

    if prev_value == 0:
        delta = "N/A"
    else:
        perc_change = ((current_value - prev_value) / prev_value) * 100
        perc_change = round(perc_change, 1)
        delta = str(perc_change) + "% vs " + str(target_year - 1)
    
    st.metric(
        label=f"Total crimes ({target_year})", 
        value=f"{int(current_value):,}", 
        delta=delta,
        delta_color="inverse"
    )

else:
    latest_month = data_filtered['Month'].max()
    current_value = data_copied[data_copied['Month'] == latest_month]['RegisteredCrimes'].sum()
    prev_month = latest_month - pd.DateOffset(months=1)
    prev_value_month = data_copied[data_copied['Month'] == prev_month]['RegisteredCrimes'].sum()

    if prev_value_month == 0:
        delta = "N/A"
    else:
        perc_change = ((current_value - prev_value_month) / prev_value_month) * 100
        perc_change = round(perc_change, 1)
        delta = str(perc_change) + "% vs " + prev_month.strftime('%b %Y')

    st.metric(
            label=f"Total crimes ({latest_month.strftime('%b %Y')})", 
            value=f"{int(current_value):,}", 
            delta=delta,
            delta_color="inverse"
        )

#Co-author A's metrics
monthly = filtered.groupby("Month", as_index=False)["RegisteredCrimes"].sum()
by_neighborhood = filtered.groupby(["NeighbourhoodID", "Neighbourhood Name"], as_index=False)["RegisteredCrimes"].sum()
total = int(filtered["RegisteredCrimes"].sum())
active_months = max(1, filtered["Month"].nunique())
peak = monthly.loc[monthly["RegisteredCrimes"].idxmax(), "Month"].strftime("%b %Y") if not monthly.empty else "—"

k1, k2, k3, k4 = st.columns(4)
k1.metric("Total registered reports in time range", f"{total:,}")
k2.metric("Neighborhoods", f"{by_neighborhood['Neighbourhood Name'].nunique():,}")
k3.metric("Monthly average in time range", f"{total / active_months:,.0f}")
k4.metric("Busiest month in time range", peak)

st.divider()

#first 4 Visualisations 
#first two fogires: line chart for trends and bar chart for top crime types
col1, col2 = st.columns(2)

with col1:
    st.subheader(f"{timetype} Incident Volume")
    
    if not selected_buurten:
        trend_data = data_filtered.groupby(time_col)['RegisteredCrimes'].sum().reset_index()
        trend_data['Neighbourhood Name'] = 'All Selected Neighbourhoods (Total)'
    else:
        trend_data = data_filtered.groupby([time_col, 'Neighbourhood Name'])['RegisteredCrimes'].sum().reset_index()

    title_suffix = f"({year_range[0]}-{year_range[1]})" if timetype == "Yearly" else f"({selected_year})"
    fig_line = px.line(trend_data, x=time_col, y='RegisteredCrimes', color='Neighbourhood Name',
                       title=f"Filtered Incident Trends {title_suffix}",
                       markers=True)
        
    st.plotly_chart(fig_line, use_container_width=True)

with col2:
    st.subheader("Crime Type Distribution")

    # Always determine the top 10 crime types based on the broader dataset context
    base_bar_data = data_monthly[data_monthly['Year'].isin(data_filtered['Year'].unique())]
    top_crimes_list = base_bar_data.groupby('CrimeType')['RegisteredCrimes'].sum().nlargest(10).index

    # Apply filters: if user selected specific crimes in the sidebar, honor those; otherwise use the top 10 list
    if selected_crimes:
        bar_data = data_filtered[data_filtered['CrimeType'].isin(selected_crimes)]
        chart_title = 'Selected Crime Categories'
    else:
        bar_data = data_filtered[data_filtered['CrimeType'].isin(top_crimes_list)]
        chart_title = 'Top 5 Crime Categories'

    # Aggregate by neighbourhood and crime type
    bar_data = bar_data.groupby(['Neighbourhood Name', 'CrimeType'])['RegisteredCrimes'].sum().reset_index()

    # Keep only the top 5 crime types within the current selection
    top5_crimes = bar_data.groupby('CrimeType')['RegisteredCrimes'].sum().nlargest(5).index
    bar_data = bar_data[bar_data['CrimeType'].isin(top5_crimes)]

    # Keep only the top 10 neighbourhoods by total registered crimes
    top10_hoods = bar_data.groupby('Neighbourhood Name')['RegisteredCrimes'].sum().nlargest(10).index
    bar_data = bar_data[bar_data['Neighbourhood Name'].isin(top10_hoods)]

    fig_bar = px.bar(bar_data, x='Neighbourhood Name', y='RegisteredCrimes', color='CrimeType',
                     barmode='relative', title=chart_title)
    fig_bar.update_layout(barmode='stack')
    st.plotly_chart(fig_bar, use_container_width=True)
    
st.divider()

#third and fourth figure: heatmap for high-risk identification and scatter plot for socioeconomic correlation
col3, col4 = st.columns(2)

with col3:
    st.subheader("High-Risk Identification")

    excluded = ["Bedrijventerrein De Wetering", "Bedrijvengebied Papendorp"]

    # crimes: neighbourhood x (year or month)
    crimes_pivot = data_filtered.pivot_table(
        index="Neighbourhood Name", columns=time_col, values="RegisteredCrimes",
        aggfunc="sum", fill_value=0,
    )
    crimes_pivot = crimes_pivot[~crimes_pivot.index.isin(excluded)]

    # population: neighbourhood x year
    pop_wide = population_long.pivot_table(
        index="Neighbourhood Name", columns="Year", values="population", aggfunc="first"
    )
    pop_wide = pop_wide.reindex(columns=range(pop_wide.columns.min(), max_year + 1)).ffill(axis=1)

    if timetype == "Yearly":
        pop_aligned = pop_wide.reindex(index=crimes_pivot.index, columns=crimes_pivot.columns)
    else:
        # monthly: every month uses the population of the selected year
        pop_year = pop_wide[selected_year].reindex(crimes_pivot.index)
        pop_aligned = pd.DataFrame({c: pop_year for c in crimes_pivot.columns})

    rate = (crimes_pivot / pop_aligned).replace([np.inf, -np.inf], np.nan).fillna(0)
    heatmap_log = np.log10(rate * 1000 + 1e-6)

    if not selected_buurten:   # top 10 if nothing is selected
        heatmap_data = heatmap_log.loc[heatmap_log.sum(axis=1).nlargest(10).index].copy()
    else:
        heatmap_data = heatmap_log.copy()

    if timetype == "Monthly":
        heatmap_data.columns = heatmap_data.columns.strftime("%Y-%m")
    else:
        heatmap_data.columns = heatmap_data.columns.astype(str)

    fig_heatmap = px.imshow(
        heatmap_data,
        text_auto=False,
        aspect="auto",
        color_continuous_scale="Reds",
        title=f"{timetype} Incident Frequency Heatmap - log per 1000 inhabitants",
    )
    st.plotly_chart(fig_heatmap, use_container_width=True)

with col4:
    st.subheader("Socioeconomic Factors")

    if timetype == "Monthly":
        st.info("Income data is only available per year, so this analysis is shown "
                "in the 'Yearly' time resolution. Switch the sidebar toggle to view it.")
    else:

        #merges socioeconomic data with crime&population data 
        yearly_crime_for_socio = data_filtered.groupby(['Neighbourhood Name', 'Year'])['RegisteredCrimes'].sum().reset_index()
        data_socio_filtered = pd.merge(yearly_crime_for_socio, data_income_long, on=['Neighbourhood Name', 'Year'], how='inner')
        data_socio_filtered = pd.merge(population_long, data_socio_filtered, on = ["Neighbourhood Name", "Year"], how = "inner")

        #filter for 0 entries
        data_socio_filtered = data_socio_filtered[data_socio_filtered["Neighbourhood Name"] != "Bedrijventerrein De Wetering"]
        data_socio_filtered = data_socio_filtered[data_socio_filtered["Neighbourhood Name"] != "Bedrijvengebied Papendorp"]

        #transform to string and integer datatypes
        data_socio_filtered["Year"] = data_socio_filtered["Year"].astype(str)
        data_socio_filtered["RegisteredCrimes"] = data_socio_filtered["RegisteredCrimes"].astype(int)

        #1000 inhabitants
        data_socio_filtered["pop_k"] = data_socio_filtered["population"] / 1000

        #take the log for the Negative Binomial Model
        data_socio_filtered["log_income"] = np.log(data_socio_filtered["AverageIncome"])

        #crime rate (normalized for population)
        data_socio_filtered["CrimeRate"] = data_socio_filtered["RegisteredCrimes"] / data_socio_filtered["pop_k"]
        years = sorted(data_socio_filtered["Year"].unique())
        palette = px.colors.qualitative.Set1          # distinct, high-contrast colors
        color_map = {y: palette[i % len(palette)] for i, y in enumerate(years)}

        fig = px.scatter(
            data_socio_filtered,
            x="AverageIncome", 
            y="CrimeRate",        # raw income, matches the fit lines
            color="Year", 
            color_discrete_map=color_map,
            category_orders={"Year": years},
            hover_name="Neighbourhood Name", 
            log_x=True, log_y=True,
            labels={
                "AverageIncome": "Average household income (x 1,000 €)",
                "CrimeRate": "Registered crimes per 1000 inhabitants",
            },
            title="<b>Crimes 1000 inhabitants vs average household income (log-log)</b>",)

        
        def to_rgba(c, a):
            c = c.strip()
            if c.startswith("#"):
                h = c.lstrip("#")
                r, g_, b = (int(h[i:i+2], 16) for i in (0, 2, 4))
            else:  # "rgb(r,g,b)" or "rgba(r,g,b,a)"
                r, g_, b = (int(float(x)) for x in re.findall(r"[\d.]+", c)[:3])
            return f"rgba({r},{g_},{b},{a})"


        for year, g in data_socio_filtered.groupby("Year"):
            if len(g) < 3:
                continue
            m = smf.negativebinomial(
                "RegisteredCrimes ~ log_income", data=g, offset=np.log(g["pop_k"])
            ).fit(disp=0)

            print(f"Summary statistics for the year {year}: ", m.summary())

            #test slope parameter on significance
            m0 = smf.negativebinomial("RegisteredCrimes ~ 1", data=g, offset=np.log(g["pop_k"])).fit(disp=0)

            lr = 2 * (m.llf - m0.llf)
            p_lr = stats.chi2.sf(lr, df=1)

            #test alpha on difference to a Poisson model
            pois = smf.poisson("RegisteredCrimes ~ log_income", data=g, offset=np.log(g["pop_k"])).fit(disp=0)

            lr_a = 2 * (m.llf - pois.llf)
            p_alpha = 0.5 * stats.chi2.sf(lr_a, df=1)

            print("Statistical tests done!")
            
            grid = pd.DataFrame({"income": np.linspace(g["AverageIncome"].min(), g["AverageIncome"].max(), 100)})
            grid["log_income"] = np.log(grid["income"])

            X = np.column_stack([np.ones(len(grid)), grid["log_income"].values])
            k = X.shape[1]
            beta = m.params.iloc[:k].values
            cov = m.cov_params().iloc[:k, :k].values
            eta = X @ beta
            se = np.sqrt(np.einsum("ij,jk,ik->i", X, cov, X))
            mean = np.exp(eta)
            lo, hi = np.exp(eta - 1.96 * se), np.exp(eta + 1.96 * se)

            col = color_map[year]
            fig.add_trace(go.Scatter(
                x=grid["income"], y=mean, mode="lines",
                name=f"{year} NB fit", line=dict(color=col, width=2), legendgroup=year, showlegend=False
            ))
            fig.add_trace(go.Scatter(
                x=np.r_[grid["income"], grid["income"][::-1]],
                y=np.r_[hi, lo[::-1]],
                fill="toself", fillcolor=to_rgba(col, 0.15),
                line=dict(width=0), hoverinfo="skip", legendgroup=year, showlegend=False
            ))

        st.plotly_chart(fig, use_container_width=True, theme=None)

st.divider()


#temperature analysis
st.subheader("Crime types most correlated with temperature")
temp_data = data_monthly.copy()
if selected_buurten:
    temp_data = temp_data[temp_data['Neighbourhood Name'].isin(selected_buurten)]
if selected_crimes:
    temp_data = temp_data[temp_data['CrimeType'].isin(selected_crimes)]

if timetype == "Yearly":
    temp_data = temp_data[temp_data['Year'] >= year_range[0]]   
else:
    temp_data = temp_data[temp_data['Year'] == selected_year]

if temp_data.empty:
    st.info("No data in the current selection, so the temperature analysis is skipped.")
else:
    start = temp_data["Month"].min().strftime("%Y-%m-%d")
    end = min(
        temp_data["Month"].max() + pd.offsets.MonthEnd(0),
        pd.Timestamp.now().normalize() - pd.Timedelta(days=7), 
    ).strftime("%Y-%m-%d")

    try:
        daily = get_historical_daily(start, end)
    except requests.RequestException:
        st.warning("Weather data could not be loaded.")
        daily = None

    if daily is not None:
        monthly_weather = (
            daily.set_index("time").resample("MS")
            .agg(temp_mean=("temperature_2m_mean", "mean"),
                 precip_sum=("precipitation_sum", "sum"))
            .reset_index().rename(columns={"time": "Month"})
        )

        c1, c2, c3 = st.columns(3)
        top_n = c1.slider("Number of crime types", 1, 5, 2)
        min_avg = c2.number_input("Min. average monthly reports", 0, 500, 10)
        direction = c3.radio("Show", ["Strongest (absolute)", "Positive", "Negative"], horizontal=True)

        wide = (
            temp_data[temp_data["CrimeType"] != "Totaal misdrijven"]
            .pivot_table(index=pd.Grouper(key="Month", freq="MS"), columns="CrimeType",
                         values="RegisteredCrimes", aggfunc="sum", fill_value=0)
        )
        temp = monthly_weather.set_index("Month")["temp_mean"].reindex(wide.index)
        wide = wide.loc[temp.notna(), wide.mean() >= min_avg]
        temp = temp.dropna()

        if wide.empty or temp.empty:
            st.info("Not enough overlapping crime and weather data in the selected period.")
        else:
            rho = wide.apply(lambda s: s.corr(temp, method="spearman")).dropna()

            if direction == "Positive":
                top = rho.nlargest(top_n)
            elif direction == "Negative":
                top = rho.nsmallest(top_n)
            else:
                top = rho.reindex(rho.abs().sort_values(ascending=False).index).head(top_n)

            # 1) correlation bars
            fig_r = px.bar(top.sort_values(), orientation="h",
                           labels={"value": "Spearman correlation with mean temperature", "CrimeType": ""},
                           title="<b>Correlation with monthly mean temperature</b>")
            fig_r.update_layout(showlegend=False)
            st.plotly_chart(fig_r, use_container_width=True)

            # 2) standardized monthly series vs temperature (+ observed gap and forecast)
            z = lambda s: (s - s.mean()) / s.std()
            long = z(wide[top.index]).reset_index().melt(id_vars="Month", var_name="CrimeType", value_name="z")

            fig_l = px.line(long, x="Month", y="z", color="CrimeType",
                            labels={"z": "Standardized monthly reports (z-score)"},
                            title="<b>Monthly pattern vs temperature</b>")
            fig_l.add_trace(go.Scatter(x=temp.index, y=z(temp), name="Mean temperature",
                           legendgroup="temp",
                           line=dict(color="black", dash="dash", width=3)))

            if st.checkbox("Add temperature forecast", value=True):
                try:
                    today = pd.Timestamp.now(tz="Europe/Amsterdam").normalize().tz_localize(None)
                    parts = [get_forecast_daily(16, 7)[["time", "temperature_2m_mean"]]]

                    # ~30 days ahead (falls back to the 16-day forecast if unavailable)
                    try:
                        parts.append(get_seasonal_daily(45))
                    except (requests.RequestException, KeyError, ValueError):
                        st.caption("Seasonal forecast unavailable, showing the 16-day forecast only.")

                    ext = (pd.concat(parts).drop_duplicates("time", keep="first")
                             .sort_values("time"))
                    ext = ext[ext["time"] <= today + pd.Timedelta(days=30)]

                    fc_m = ext.set_index("time")["temperature_2m_mean"].resample("MS").mean()
                    fc_z = (fc_m - temp.mean()) / temp.std()

                    # start the forecast line at the last measured point so it connects
                    fc_line = pd.concat([z(temp).iloc[[-1]], fc_z[fc_z.index > temp.index.max()]])

                    fig_l.add_trace(go.Scatter(
                        x=fc_line.index, y=fc_line.values, name="Temperature (forecast)",
                        mode="lines+markers", line=dict(color="crimson", dash="dot", width=3)))
                except requests.RequestException:
                    st.warning("Forecast could not be loaded.")

            fig_l.update_layout(legend=dict(orientation="h", y=-0.3))
            st.plotly_chart(fig_l, use_container_width=True)
map_tab, patterns_tab, data_tab = st.tabs(
    ["Neighborhood map", "Month × incident type", "Data"]
)
# ---- Dashboard panel ----

with map_tab:
    boundary_level = st.selectbox("Boundary level", ["Neighbourhood", "District"], help="Wijk totals combine the crime counts of the neighborhoods within each district.")
    st.subheader(f"Registered reports by {boundary_level.lower()}")
    gpkg_bytes = DEFAULT_GPKG.read_bytes() if DEFAULT_GPKG.exists() else None
    if gpkg_bytes is None:
        st.info(f"Neighborhood boundaries were not found at {DEFAULT_GPKG}. The charts and tables still work.")
        st.dataframe(by_neighborhood.sort_values("RegisteredCrimes", ascending=False), use_container_width=True, hide_index=True)
    else:
        try:
            if boundary_level == "Neighbourhood":
                geo = read_boundaries(gpkg_bytes, "buurten")
                geo["_join"] = geo["buurtcode"].astype(str).str.strip()
                crime_counts = by_neighborhood[["NeighbourhoodID", "RegisteredCrimes"]].copy()
                crime_counts["_join"] = crime_counts["NeighbourhoodID"].astype(str).str.strip()
                geo = geo.merge(crime_counts[["_join", "RegisteredCrimes"]], on="_join", how="inner")
                geo = geo.rename(columns={"buurtnaam": "MapName", "RegisteredCrimes": "ReportCount"})
            else:
                buurten = read_boundaries(gpkg_bytes, "buurten")
                buurten["buurtcode"] = buurten["buurtcode"].astype(str).str.strip()
                buurten["wijkcode"] = buurten["wijkcode"].astype(str).str.strip()
                crime_counts = by_neighborhood[["NeighbourhoodID", "RegisteredCrimes"]].copy()
                crime_counts["NeighbourhoodID"] = crime_counts["NeighbourhoodID"].astype(str).str.strip()
                wijk_counts = buurten[["buurtcode", "wijkcode"]].merge(
                    crime_counts, left_on="buurtcode", right_on="NeighbourhoodID", how="inner"
                ).groupby("wijkcode", as_index=False)["RegisteredCrimes"].sum()
                geo = read_boundaries(gpkg_bytes, "wijken")
                geo["_join"] = geo["wijkcode"].astype(str).str.strip()
                wijk_counts["_join"] = wijk_counts["wijkcode"].astype(str).str.strip()
                geo = geo.merge(wijk_counts[["_join", "RegisteredCrimes"]], on="_join", how="inner")
                geo = geo.rename(columns={"wijknaam": "MapName", "RegisteredCrimes": "ReportCount"})

            if geo.empty:
                raise ValueError(f"No Utrecht {boundary_level.lower()} boundaries matched the crime data.")
            geo["ReportCount"] = pd.to_numeric(geo["ReportCount"], errors="coerce").fillna(0)
            geo["LogReportCount"] = np.log1p(geo["ReportCount"])
            geo = geo.to_crs(4326)
            # OpenStreetMap is used because CARTO basemaps now require an API key.
            m = folium.Map(location=[52.09, 5.12], zoom_start=11, tiles="OpenStreetMap", control_scale=True)
            low = float(geo["LogReportCount"].min())
            high = float(geo["LogReportCount"].max())
            if low == high:
                high = low + 1
            colors = linear.YlOrRd_09.scale(low, high)
            colors.caption = "log(1 + registered reports)"
            colors.add_to(m)
            folium.GeoJson(
                geo.__geo_interface__,
                name=f"{boundary_level} reports",
                style_function=lambda feature: {
                    "fillColor": colors(feature["properties"].get("LogReportCount", 0)),
                    "color": "#344054",
                    "weight": 1.1,
                    "fillOpacity": 0.72,
                },
                highlight_function=lambda _: {"weight": 2.5, "color": "#111827", "fillOpacity": 0.88},
                tooltip=folium.GeoJsonTooltip(
                    fields=["MapName", "ReportCount"],
                    aliases=[boundary_level, "Registered reports"],
                    localize=True,
                ),
            ).add_to(m)
            west, south, east, north = geo.total_bounds
            m.fit_bounds([[south, west], [north, east]], padding=(12, 12), max_zoom=12)
            folium.LayerControl(collapsed=True).add_to(m)
            st_folium(m, use_container_width=True, height=620, returned_objects=[])
            st.caption(f"Boundaries: CBS 2025 GeoPackage. Report counts are aggregated to the selected {boundary_level.lower()} level.")
        except Exception as exc:
            st.error(f"Could not draw the neighborhood map: {exc}")
            st.dataframe(by_neighborhood.sort_values("RegisteredCrimes", ascending=False), use_container_width=True, hide_index=True)

with patterns_tab:
    st.subheader("Incident type frequency by month")
    heat = filtered.assign(MonthLabel=filtered["Month"].dt.strftime("%Y-%m")).pivot_table(index="CrimeType", columns="MonthLabel", values="RegisteredCrimes", aggfunc="sum", fill_value=0)
    if not heat.empty:
        # Keep the heatmap legible by prioritizing incident types with the most reports.
        heat = heat.loc[heat.sum(axis=1).sort_values(ascending=False).head(25).index]
        log_heat = np.log1p(heat)
        fig = px.imshow(log_heat, aspect="auto", color_continuous_scale="YlOrRd", labels=dict(x="Month", y="Incident type", color="log(1 + reports)"))
        fig.update_layout(margin=dict(l=10, r=10, t=20, b=10), height=max(500, 24 * len(heat)))
        st.plotly_chart(fig, use_container_width=True)
        st.caption("Showing up to 25 incident types, ordered by total reports in the selected period.")
    else:
        st.info("No reports match the selected filters.")

with data_tab:
    st.subheader("Total reports by neighborhood in timeframe")
    st.dataframe(by_neighborhood.sort_values("RegisteredCrimes", ascending=False), use_container_width=True, hide_index=True)
    st.download_button("Download filtered data (CSV)", filtered.to_csv(index=False).encode("utf-8"), "utrecht_crime_filtered.csv", "text/csv")
