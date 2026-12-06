# Four-city heat integration study

A retrospective feasibility study for Houston, Phoenix, Miami, and Sacramento. Each study area is represented by one NOAA airport station and its selected host county. The locations are proposed study sites and imply no research partnerships.

## Run the dashboard

Use Python 3.10–3.12.

```sh
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

The app uses a frozen public extract and requires no API keys. Open the Methods and downloads tab for the technical report and data. Deploy on [Streamlit Community Cloud](https://share.streamlit.io/) by selecting the GitHub repository, the main branch, and app.py.

## Rebuild and verify

```sh
python build_data.py --raw raw --fetch
python verify.py
python -m pip install reportlab
python make_report.py
```

Omit --fetch when the four station .dly files and svi.csv are already in raw. Upstream GHCN files can be revised. The committed extract preserves the inputs used for the reported results. The optional report build uses a local copy of the Plotly USA 110m basemap. The analysis uses daily TMAX in tenths of a degree Celsius and the 2022 national county SVI overall percentile. The heat-day fraction uses nonmissing days as the denominator. The 35 °C cutoff is a repeatable analytical choice.

- [NOAA GHCN-Daily files and documentation](https://www.ncei.noaa.gov/pub/data/ghcn/daily/)
- [CDC/ATSDR SVI download](https://www.atsdr.cdc.gov/place-health/php/svi/svi-data-documentation-download.html)
- [Plotly USA 110m geometry](https://cdn.plot.ly/usa_110m.json)
