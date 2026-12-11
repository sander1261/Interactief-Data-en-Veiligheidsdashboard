import streamlit as st
import pandas as pd
import plotly.express as px

#TODO: normalise the numbers (based on inhbaitants or people working there) to make comparing neighborhoods fairly possible

st.set_page_config(page_title='Utrecht Crime Dashboard', layout="wide")
st.title("Utrecht Public Safety & Socioeconomic Dashboard")
st.markdown('Interactive analysis of spatial and temporal crime data in the municipality of Utrecht.')

#loading the (static) datasets
#TODO: currently the data is static and put inside the folder, we need to automate it with an API to retrieve, pre-process the data and then cache it in here.
@st.cache_data
def load_monthly_crime_data():
    data = pd.read_csv('crime_by_type_monthly_long_utrecht_2021_2025.csv')
    data['Month'] = pd.to_datetime(data['Month'], format='%Y-%m')
    data['RegisteredCrimes'] = data['RegisteredCrimes'].fillna(0) # TODO: this should be done during pre-processing, then this can be removed
    return data

@st.cache_data
def load_income_data():
    data_income = pd.read_csv("income_timeseries_wo_NA.csv")
    income_long=data_income.melt(id_vars=['WijkenEnBuurten'], var_name='Year', value_name="AverageIncome")
    income_long.rename(columns={'WijkenEnBuurten': 'Buurtnaam'}, inplace=True) #TODO: should be made the same name in pre-processing
    income_long['Year'] = income_long['Year'].astype(int)
    return income_long

data_monthly = load_monthly_crime_data()
data_income_long =load_income_data()




#sidebar code
st.sidebar.header('Dashboard filters')

#neighborhood and crime type selection
all_neighborhoods = sorted(data_monthly['Buurtnaam'].unique())
selected_buurten=st.sidebar.multiselect(
    "Select specific neighborhoods", 
    options=all_neighborhoods,
    help="Leave blank to view the aggregated total for the entire city and the top 10 neighborhoods by crime volume for most figures."
)

all_crimes = sorted(data_monthly['CrimeType'].unique())
selected_crimes = st.sidebar.multiselect(
    'Select specific crime types', 
    options=all_crimes,
    help="Leave blank to include all reported crimes and the top 10 crime types by crime volume for most figures."
)

st.sidebar.divider()

#time toggle
timetype = st.sidebar.radio("Time Resolution", ["Yearly", "Monthly"])

min_year = int(data_monthly['Year'].min())
max_year=int(data_monthly['Year'].max())

if timetype == "Yearly":
    year_range = st.sidebar.slider('Select Year Range', min_year, max_year, (min_year, max_year))
    data_filtered = data_monthly[(data_monthly['Year'] >= year_range[0]) & (data_monthly['Year'] <= year_range[1])]
    time_col = 'Year'
else:
    selected_year=st.sidebar.selectbox("Select a Specific Year", range(min_year, max_year + 1))
    data_filtered = data_monthly[data_monthly['Year'] == selected_year]
    time_col = 'Month'

if selected_buurten:
    data_filtered=data_filtered[data_filtered['Buurtnaam'].isin(selected_buurten)]

if selected_crimes:
    data_filtered = data_filtered[data_filtered['CrimeType'].isin(selected_crimes)]


#MAIN DASHBOARD CODE


#calculate percentagewise difference of current and previous timeframe
data_copied = data_monthly.copy()
if selected_buurten:
    data_copied = data_copied[data_copied['Buurtnaam'].isin(selected_buurten)]
if selected_crimes:
    data_copied = data_copied[data_copied['CrimeType'].isin(selected_crimes)]

st.subheader("Summary Metrics")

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
    
#first two fogires: line chart for trends and bar chart for top crime types
col1, col2 = st.columns(2)

with col1:
    st.subheader(f"{timetype} Incident Volume")
    
    if not selected_buurten:
        trend_data = data_filtered.groupby(time_col)['RegisteredCrimes'].sum().reset_index()
        trend_data['Buurtnaam'] = 'All Selected Areas (Total)'
    else:
        trend_data = data_filtered.groupby([time_col, 'Buurtnaam'])['RegisteredCrimes'].sum().reset_index()

    title_suffix = f"({year_range[0]}-{year_range[1]})" if timetype == "Yearly" else f"({selected_year})"
    fig_line = px.line(trend_data, x=time_col, y='RegisteredCrimes', color='Buurtnaam',
                       title=f"Filtered Incident Trends {title_suffix}",
                       markers=True)
        
    st.plotly_chart(fig_line, use_container_width=True)

with col2:
    st.subheader("Crime Type Distribution")
    
    if not selected_buurten:
        top_buurten_bar = data_filtered.groupby('Buurtnaam')['RegisteredCrimes'].sum().nlargest(10).index
        bar_data = data_filtered[data_filtered['Buurtnaam'].isin(top_buurten_bar)]
    else:
        bar_data=data_filtered
        
    top_crimes_list = bar_data.groupby('CrimeType')['RegisteredCrimes'].sum().nlargest(5).index
    bar_data = bar_data[bar_data['CrimeType'].isin(top_crimes_list)]
    bar_data = bar_data.groupby(['Buurtnaam', 'CrimeType'])['RegisteredCrimes'].sum().reset_index()
    
    fig_bar = px.bar(bar_data, x='Buurtnaam', y='RegisteredCrimes', color='CrimeType', barmode='stack',
                     title='Top Crime Categories (in Selection)')
    st.plotly_chart(fig_bar, use_container_width=True)

st.divider()

#third and fourth figure: heatmap for high-risk identification and scatter plot for socioeconomic correlation
col3, col4 = st.columns(2)

with col3:
    st.subheader("High-Risk Identification")

    heatmap_data = data_filtered.pivot_table(index='Buurtnaam', columns=time_col, values='RegisteredCrimes', aggfunc='sum')
    heatmap_data = heatmap_data.fillna(0)
    
    if not selected_buurten: #show top 10 if no neighborhoods are selected
        top_buurten_heat = heatmap_data.sum(axis=1).nlargest(10).index
        heatmap_data = heatmap_data.loc[top_buurten_heat]
        
    if timetype == 'Monthly':
        heatmap_data.columns = heatmap_data.columns.strftime('%Y-%m')
    else:
        heatmap_data.columns = heatmap_data.columns.astype(str)
        
    fig_heatmap = px.imshow(heatmap_data, text_auto=False, aspect="auto",
                            color_continuous_scale='Reds',
                            title=f"{timetype} Incident Frequency Heatmap")
    st.plotly_chart(fig_heatmap, use_container_width=True)

with col4:
    st.subheader("Socioeconomic Correlation (Yearly Basis)")

    #merges socioeconomic data with crime data
    yearly_crime_for_socio = data_filtered.groupby(['Buurtnaam', 'Year'])['RegisteredCrimes'].sum().reset_index()
    data_socio_filtered = pd.merge(yearly_crime_for_socio, data_income_long, on=['Buurtnaam', 'Year'], how='inner')
    
    # Rename columns so they look good in the chart 
    data_socio_filtered = data_socio_filtered.rename(columns={
        "AverageIncome": "Average Household Income (x 1,000 euro)",
        "RegisteredCrimes": "Filtered Registered Crimes"
    })

    fig_scatter = px.scatter(
        data_socio_filtered, 
        x="Average Household Income (x 1,000 euro)", 
        y="Filtered Registered Crimes", 
        color="Year",
        trendline="ols",
        hover_name="Buurtnaam",
        title="Filtered Crime Volume vs Average Household Income"
    )
    st.plotly_chart(fig_scatter, use_container_width=True)