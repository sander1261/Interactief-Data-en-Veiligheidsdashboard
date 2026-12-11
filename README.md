# Utrecht Public Safety & Socioeconomic Dashboard

## Running the app

## Run with Docker

Requirements: Docker Desktop with Docker Compose.

From this folder, run:

``` powershell
docker compose up --build
```

The first start builds the image and downloads the required datasets, which can take a few minutes. Open <http://localhost:8501> when the dashboard reports that it is running. Stop the container with `Ctrl+C`, then run `docker compose down` to remove it.

## Run without Docker

#### Windows

``` powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r .\code\requirements.txt
python .\code\run_all.py
python -m streamlit run .\code\app.py
```

#### MacOS

``` bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r code/requirements.txt
python code/run_all.py
python -m streamlit run code/app.py
```


## Data Collection and Preparation

### Dashboard
- `code/app.py`: main dashboard. It reads the data from the `output/` folders and combines them for the visualisations.

### Data download
- `code/api_socioeconomic_data.py`: downloads the annual CBS "Kerncijfers wijken en buurten" tables into `data/income_data_api/`.
- `code/api_geodata.py`: downloads the spatial boundaries for the Netherlands to `data/wijkenbuurten_2025.gpkg`
- `code/download_crime_monthly.py`: downloads monthly crime data into `./data/crime_data/crime_utrecht_buurten_monthly_2021_2025.csv`

### Data processing
- `code/create_crime_lookup.py`: creates a look-up `.csv`for crime-codes for preprocessing later and saves to `./data/crime_data/crime_type_lookup.csv`
- `code/income_time_series.py`: filters for Utrecht neighborhoods and saves annual income series to `output/data/income/` as `income_timeseries_wo_NA.csv` (plus a `_w_NA` variant).
- `code/population_time_series copy.py`: same for population, saved to `output/data/population/` as `population_timeseries_wo_NA.csv` (plus a `_w_NA` variant).

## Existing Indicators and Visualizations

The dashboard supports public-safety monitoring through registered-report volume, change over the previous year/month, monthly or yearly crime trends, crime-type comparisons, and neighborhood/district concentration. The interactive map joins filtered counts to CBS 2025 neighborhood boundaries and colors log-transformed counts. A frequency heatmap compares report counts by time and area or incident type; stacked bars show leading incident categories. An income-versus-crime scatterplot joins yearly neighbourhood crime totals to CBS average-income estimates and adds an OLS trendline; this is descriptive. KPI tiles also report selected-period totals, neighbourhoods represented, monthly average, and busiest month. The indicators are generated in `code/app.py` from the prepared crime CSV, the income series, and for the map, the GeoPackage.
