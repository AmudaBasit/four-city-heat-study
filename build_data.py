"""Build the frozen study extract from the original agency files."""
import argparse
import calendar
import csv
from datetime import date, timedelta
from pathlib import Path
from urllib.request import urlretrieve

ROOT = Path(__file__).resolve().parent
NOAA = "https://www.ncei.noaa.gov/pub/data/ghcn/daily/all"
SVI = "https://svi.cdc.gov/Documents/Data/2022/csv/states_counties/SVI_2022_US_county.csv"
SITES = (
    ("Houston", "TX", "48201", "USW00012960", 29.9844, -95.3608, "Heat, flooding, industrial exposure"),
    ("Phoenix", "AZ", "04013", "USW00023183", 33.4278, -112.0036, "Heat in an arid urban environment"),
    ("Miami", "FL", "12086", "USW00012839", 25.7881, -80.3169, "Heat and coastal flooding"),
    ("Sacramento", "CA", "06067", "USW00023232", 38.5069, -121.495, "Heat and wildfire smoke"),
)
FIRST = date(2023, 5, 1)
LAST = date(2023, 9, 30)


def station_values(path, station):
    values = {}
    with path.open(encoding="ascii") as source:
        for row in source:
            if row[:11] != station or row[11:15] != str(FIRST.year) or row[17:21] != "TMAX":
                continue
            month = int(row[15:17])
            for day in range(1, calendar.monthrange(FIRST.year, month)[1] + 1):
                offset = 21 + (day - 1) * 8
                tmax = int(row[offset:offset + 5])
                if tmax != -9999 and row[offset + 6] == " ":
                    values[date(FIRST.year, month, day)] = tmax
    return values


def build(raw, fetch):
    raw.mkdir(exist_ok=True, parents=True)
    files = {f"{site[3]}.dly": f"{NOAA}/{site[3]}.dly" for site in SITES}
    files["svi.csv"] = SVI
    if fetch:
        for name, url in files.items():
            urlretrieve(url, raw / name)
    with (raw / "svi.csv").open(encoding="utf-8-sig", newline="") as source:
        county = {row["FIPS"].zfill(5): row for row in csv.DictReader(source)}
    output = ROOT / "data" / "heat.csv"
    output.parent.mkdir(exist_ok=True)
    with output.open("w", newline="", encoding="utf8") as target:
        writer = csv.writer(target)
        writer.writerow(["city", "state", "fips", "station", "lat", "lon", "context",
                         "county", "svi_2022", "date", "tmax_tenths_c"])
        for site in SITES:
            row = county[site[2]]
            percentile = float(row["RPL_THEMES"])
            if not 0 <= percentile <= 1:
                raise ValueError(f"Invalid SVI for county {site[2]}")
            readings = station_values(raw / f"{site[3]}.dly", site[3])
            if not any(FIRST <= day <= LAST for day in readings):
                raise ValueError(f"No observations in study window for {site[3]}")
            for offset in range((LAST - FIRST).days + 1):
                day = FIRST + timedelta(days=offset)
                writer.writerow([*site, row["COUNTY"], percentile, day, readings.get(day, "")])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=Path("raw"))
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    build(args.raw, args.fetch)

