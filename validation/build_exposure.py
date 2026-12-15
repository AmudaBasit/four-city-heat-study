"""Build the station-day exposure table for the validation study from GHCN-Daily and CDC/ATSDR SVI files."""
import argparse
import calendar
import csv
from datetime import date, timedelta
from pathlib import Path
from urllib.request import urlretrieve

from config import REGIONS, TEST_SEASON, TRAIN_SEASON

ROOT = Path(__file__).resolve().parent.parent
NOAA = "https://www.ncei.noaa.gov/pub/data/ghcn/daily/all"
SVI = "https://svi.cdc.gov/Documents/Data/2022/csv/states_counties/SVI_2022_US_county.csv"
SEASONS = (TRAIN_SEASON, TEST_SEASON)


def read_dly(path, station, element):
    """Return {date: value in tenths of a degree C} for one element, dropping -9999 and flagged values."""
    years = {first.year for first, _ in SEASONS}
    values = {}
    with path.open(encoding="ascii") as source:
        for row in source:
            if row[:11] != station or row[17:21] != element or int(row[11:15]) not in years:
                continue
            year, month = int(row[11:15]), int(row[15:17])
            for day in range(1, calendar.monthrange(year, month)[1] + 1):
                offset = 21 + (day - 1) * 8
                value = int(row[offset:offset + 5])
                if value != -9999 and row[offset + 6] == " ":
                    values[date(year, month, day)] = value
    return values


def build(raw, fetch, output):
    raw.mkdir(parents=True, exist_ok=True)
    stations = [(region, spec["hhs"], *site) for region, spec in REGIONS.items() for site in spec["stations"]]
    if fetch:
        for *_, station, _ in stations:
            urlretrieve(f"{NOAA}/{station}.dly", raw / f"{station}.dly")
        urlretrieve(SVI, raw / "svi.csv")
    with (raw / "svi.csv").open(encoding="utf-8-sig", newline="") as source:
        county = {row["FIPS"].zfill(5): row for row in csv.DictReader(source)}
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf8") as target:
        writer = csv.writer(target)
        writer.writerow(["region", "hhs", "city", "station", "fips", "county", "population",
                         "svi", "date", "tmax_c", "tmin_c"])
        for region, hhs, city, station, fips in stations:
            info = county[fips]
            svi, population = float(info["RPL_THEMES"]), int(float(info["E_TOTPOP"]))
            if not 0 <= svi <= 1 or population <= 0:
                raise ValueError(f"Invalid SVI or population for county {fips}")
            path = raw / f"{station}.dly"
            tmax, tmin = read_dly(path, station, "TMAX"), read_dly(path, station, "TMIN")
            for first, last in SEASONS:
                if not any(first <= day <= last for day in tmax):
                    raise ValueError(f"No TMAX observations for {station} in {first.year}")
                for offset in range((last - first).days + 1):
                    day = first + timedelta(days=offset)
                    hi, lo = tmax.get(day), tmin.get(day)
                    writer.writerow([region, hhs, city, station, fips, info["COUNTY"], population, svi, day,
                                     "" if hi is None else hi / 10, "" if lo is None else lo / 10])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=ROOT / "raw" / "validation")
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--output", type=Path, default=ROOT / "data" / "validation" / "exposure.csv")
    args = parser.parse_args()
    build(args.raw, args.fetch, args.output)
    print(f"Wrote {args.output}")
