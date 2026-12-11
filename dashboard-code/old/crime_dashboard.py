from pathlib import Path

import folium
import geopandas as gpd
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st
from branca.colormap import linear
from streamlit_folium import st_folium

INPUT_DIR = Path("./data/")
PROCESSED_DATA = Path("./output/")
CRIME_FILE = PROCESSED_DATA / "data/crime/crime_by_type_monthly_long_utrecht_2021_2025.csv"
DEFAULT_GPKG = INPUT_DIR / "wijkenbuurten_2025.gpkg"

st.set_page_config(page_title="Utrecht Crime Explorer", page_icon="🗺️", layout="wide")
st.title("Utrecht Crime & Nuisance Explorer")
st.caption("Explore registered incidents by neighborhood, month, and incident type. Counts describe registered reports; they are not a measure of individual risk.")

@st.cache_data(show_spinner="Loading and cleaning monthly crime data…")
def load_crime(path: str) -> pd.DataFrame:
    df = pd.read_csv(path, low_memory=False)
    required = {"WijkenEnBuurten", "Buurtnaam", "CrimeType", "Month", "RegisteredCrimes"}
    missing = required.difference(df.columns)
    if missing:
        raise ValueError(f"Crime CSV is missing required columns: {', '.join(sorted(missing))}")
    df["Month"] = pd.to_datetime(df["Month"], errors="coerce")
    df["RegisteredCrimes"] = pd.to_numeric(df["RegisteredCrimes"], errors="coerce").fillna(0).clip(lower=0)
    df = df.dropna(subset=["Month", "Buurtnaam"])
    df["Year"] = df["Month"].dt.year
    df["MonthName"] = df["Month"].dt.strftime("%b")
    return df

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

def find_join_column(columns):
    cols = list(columns)
    # CBS boundary files commonly use lowercase buurtcode/buurtnaam fields.
    for c in cols:
        normalized = c.lower().replace("_", "").replace(" ", "")
        if normalized in ("buurtcode", "buurtid"):
            return c
    for c in cols:
        normalized = c.lower().replace("_", "").replace(" ", "")
        if normalized in ("buurtnaam", "buurtname", "name", "naam"):
            return c
    return None

try:
    crime = load_crime(str(CRIME_FILE))
except Exception as exc:
    st.error(f"Could not load the crime data: {exc}")
    st.stop()

min_month, max_month = crime["Month"].min().date(), crime["Month"].max().date()
with st.sidebar:
    st.header("Filters")
    month_range = st.date_input("Month range", value=(min_month, max_month), min_value=min_month, max_value=max_month)
    if isinstance(month_range, tuple) and len(month_range) == 2:
        start, end = pd.Timestamp(month_range[0]), pd.Timestamp(month_range[1]) + pd.offsets.MonthEnd(0)
    else:
        start, end = pd.Timestamp(min_month), pd.Timestamp(max_month)
    types = sorted(crime["CrimeType"].dropna().astype(str).unique())
    selected_types = st.multiselect("Incident types", types, default=types)

filtered = crime[(crime["Month"] >= start) & (crime["Month"] <= end)]
if selected_types:
    filtered = filtered[filtered["CrimeType"].astype(str).isin(selected_types)]
else:
    filtered = filtered.iloc[0:0]

monthly = filtered.groupby("Month", as_index=False)["RegisteredCrimes"].sum()
by_neighborhood = filtered.groupby(["WijkenEnBuurten", "Buurtnaam"], as_index=False)["RegisteredCrimes"].sum()
total = int(filtered["RegisteredCrimes"].sum())
active_months = max(1, filtered["Month"].nunique())
peak = monthly.loc[monthly["RegisteredCrimes"].idxmax(), "Month"].strftime("%b %Y") if not monthly.empty else "—"

k1, k2, k3, k4 = st.columns(4)
k1.metric("Registered reports", f"{total:,}")
k2.metric("Neighborhoods", f"{by_neighborhood['Buurtnaam'].nunique():,}")
k3.metric("Monthly average", f"{total / active_months:,.0f}")
k4.metric("Busiest month", peak)

map_tab, trends_tab, patterns_tab, data_tab = st.tabs(["Neighborhood map", "Monthly trend", "Month × incident type", "Data"])
with map_tab:
    boundary_level = st.selectbox("Boundary level", ["Buurt", "Wijk"], help="Wijk totals combine the crime counts of the neighborhoods within each district.")
    st.subheader(f"Registered reports by {boundary_level.lower()}")
    gpkg_bytes = DEFAULT_GPKG.read_bytes() if DEFAULT_GPKG.exists() else None
    if gpkg_bytes is None:
        st.info(f"Neighborhood boundaries were not found at {DEFAULT_GPKG}. The charts and tables still work.")
        st.dataframe(by_neighborhood.sort_values("RegisteredCrimes", ascending=False), use_container_width=True, hide_index=True)
    else:
        try:
            if boundary_level == "Buurt":
                geo = read_boundaries(gpkg_bytes, "buurten")
                geo["_join"] = geo["buurtcode"].astype(str).str.strip()
                crime_counts = by_neighborhood[["WijkenEnBuurten", "RegisteredCrimes"]].copy()
                crime_counts["_join"] = crime_counts["WijkenEnBuurten"].astype(str).str.strip()
                geo = geo.merge(crime_counts[["_join", "RegisteredCrimes"]], on="_join", how="inner")
                geo = geo.rename(columns={"buurtnaam": "MapName", "RegisteredCrimes": "ReportCount"})
            else:
                buurten = read_boundaries(gpkg_bytes, "buurten")
                buurten["buurtcode"] = buurten["buurtcode"].astype(str).str.strip()
                buurten["wijkcode"] = buurten["wijkcode"].astype(str).str.strip()
                crime_counts = by_neighborhood[["WijkenEnBuurten", "RegisteredCrimes"]].copy()
                crime_counts["WijkenEnBuurten"] = crime_counts["WijkenEnBuurten"].astype(str).str.strip()
                wijk_counts = buurten[["buurtcode", "wijkcode"]].merge(
                    crime_counts, left_on="buurtcode", right_on="WijkenEnBuurten", how="inner"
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

with trends_tab:
    st.subheader("Total monthly crime and nuisance reports")
    monthly["LogReports"] = np.log1p(monthly["RegisteredCrimes"])
    fig = px.line(monthly, x="Month", y="LogReports", markers=True, labels={"Month": "Month", "LogReports": "log(1 + registered reports)"})
    fig.update_traces(line_color="#b42318", customdata=monthly[["RegisteredCrimes"]], hovertemplate="%{x|%b %Y}<br>%{customdata[0]:,.0f} reports<extra></extra>")
    fig.update_layout(margin=dict(l=10, r=10, t=20, b=10))
    st.plotly_chart(fig, use_container_width=True)
    if not monthly.empty:
        st.markdown("**Highest report neighborhoods in this period**")
        st.dataframe(by_neighborhood.nlargest(10, "RegisteredCrimes"), use_container_width=True, hide_index=True)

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
    st.subheader("Monthly reports by neighborhood")
    st.dataframe(by_neighborhood.sort_values("RegisteredCrimes", ascending=False), use_container_width=True, hide_index=True)
    st.download_button("Download filtered data (CSV)", filtered.to_csv(index=False).encode("utf-8"), "utrecht_crime_filtered.csv", "text/csv")

