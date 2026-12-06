"""Reproduce reported numbers and check the dashboard against the frozen extract."""
from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

from analysis import summarize

ROOT = Path(__file__).resolve().parent
data = pd.read_csv(ROOT / "data" / "heat.csv", dtype={"fips": str}, parse_dates=["date"])
assert len(data) == 612
assert not data.duplicated(["station", "date"]).any()
assert data["date"].min() == pd.Timestamp("2023-05-01")
assert data["date"].max() == pd.Timestamp("2023-09-30")
assert data.groupby("city")["fips"].first().to_dict() == {
    "Houston": "48201", "Phoenix": "04013", "Miami": "12086", "Sacramento": "06067"
}
expected = {
    32: [123, 148, 122, 63],
    35: [98, 137, 25, 31],
    38: [36, 114, 0, 12],
    40: [9, 90, 0, 7],
}
for cutoff, counts in expected.items():
    summary = summarize(data, cutoff)
    assert summary["observed_days"].tolist() == [153] * 4
    assert summary["hot_days"].tolist() == counts
missing = data.copy()
missing.loc[0, "tmax_tenths_c"] = float("nan")
assert summarize(missing, 35).iloc[0]["observed_days"] == 152

app = AppTest.from_file(str(ROOT / "app.py")).run(timeout=30)
assert not app.exception
app.slider[0].set_value(40).run(timeout=30)
assert not app.exception
assert app.dataframe[0].value["Threshold days"].tolist() == expected[40]
print("Verified calendar, FIPS keys, observed-day denominator, threshold counts, and app controls.")
