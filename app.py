from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from analysis import summarize

ROOT = Path(__file__).resolve().parent
st.set_page_config(page_title="Four-city heat study", layout="wide")
st.title("How does the same heat screen perform across four cities?")
st.markdown("**Cross-Jurisdictional Applicability of Integrated Geospatial Early-Warning "
            "Methodologies for Environmental Health and Public Health Preparedness**")
st.caption("Retrospective feasibility study · May–September 2023 · Four proposed study areas")
st.info("Historical research prototype. The temperature threshold is an analytical screen. "
        "Use local NWS products for official warnings.")
snapshot = ROOT / "data" / "heat.csv"
if not snapshot.is_file():
    st.error("The study extract is missing. Run python build_data.py --fetch to build it.")
    st.stop()
data = pd.read_csv(snapshot, dtype={"fips": str}, parse_dates=["date"])
overview, methods = st.tabs(["Compare cities", "Methods and downloads"])
with overview:
    cutoff = st.slider("Daily maximum temperature threshold (°C)", 30, 45, 35)
    summary = summarize(data, cutoff)
    left, right = st.columns(2)
    for panel, metric, title, scale, bounds in [
        (left, "hot_pct", "Observed days at or above the threshold (%)", "YlOrRd", [0, 100]),
        (right, "svi_2022", "2022 county social vulnerability percentile", "Teal", [0, 1]),
    ]:
        figure = px.scatter_geo(
            summary, lat="lat", lon="lon", scope="usa", color=metric,
            hover_name="city", hover_data=["county", "station"], text="city",
            color_continuous_scale=scale, range_color=bounds,
            labels={"hot_pct": "Percent", "svi_2022": "Percentile rank"},
        )
        figure.update_traces(marker={"size": 14}, textposition="top center")
        figure.update_layout(height=360, margin=dict(l=0, r=0, t=0, b=0))
        panel.subheader(title)
        panel.plotly_chart(figure, use_container_width=True)
    st.caption("Dots locate NOAA stations. The vulnerability values describe their selected host counties.")
    st.dataframe(summary.rename(columns={"city": "Study area", "county": "County",
                                        "observed_days": "Observed days", "calendar_days": "Calendar days",
                                        "hot_days": "Threshold days", "hot_pct": "Threshold days (%)",
                                        "max_c": "Peak (°C)", "svi_2022": "SVI"}),
                 hide_index=True, column_order=["Study area", "County", "Calendar days", "Observed days",
                                                 "Threshold days", "Threshold days (%)", "Peak (°C)", "SVI"])
    daily = data.assign(tmax_c=data.tmax_tenths_c / 10)
    trend = px.line(daily, x="date", y="tmax_c", color="city",
                    labels={"date": "Date", "tmax_c": "Daily maximum (°C)", "city": "Study area"})
    trend.add_hline(y=cutoff, line_dash="dash")
    st.plotly_chart(trend, use_container_width=True)
    st.download_button("Download comparison CSV", summary.to_csv(index=False), "heat-comparison.csv")
with methods:
    st.markdown(
        "GHCN-Daily TMAX records with a blank quality flag are aligned to a complete daily "
        "calendar. Missing observations stay blank and are excluded from rate denominators. "
        "A station-to-county crosswalk links observations to national county SVI ranks by "
        "five-digit county FIPS. Each area uses the same code and only site metadata varies.\n\n"
        "One station and one county represent each proposed area. The workflow does not resolve "
        "within-city heat, humidity, or individual exposure. The study does not include "
        "observed health outcomes. No predictive performance estimates are reported.\n\n"
        "[NOAA GHCN-Daily](https://www.ncei.noaa.gov/pub/data/ghcn/daily/) · "
        "[CDC/ATSDR SVI](https://www.atsdr.cdc.gov/place-health/php/svi/svi-data-documentation-download.html)"
    )
    st.download_button("Download daily study extract", snapshot.read_bytes(), "heat.csv", "text/csv")
    report = ROOT / "technical-report.pdf"
    if report.is_file():
        st.download_button("Download technical report", report.read_bytes(), report.name, "application/pdf")
