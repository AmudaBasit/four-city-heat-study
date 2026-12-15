"""Checks for the validation pipeline on synthetic data. Run: python validation/test_validation.py"""
import math
import tempfile
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

import build_exposure
import evaluate
from config import REGIONS, TEST_SEASON, TRAIN_SEASON


def dly_line(station, year, month, element, values):
    cells = "".join(f"{v:5d}   " if v is not None else "-9999   " for v in values)
    return f"{station}{year}{month:02d}{element}{cells}".ljust(269)


def test_read_dly():
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "X.dly"
        values = [300 + d for d in range(31)]
        values[1] = None
        line = list(dly_line("USW00000001", 2023, 7, "TMAX", values))
        line[21 + 2 * 8 + 6] = "X"  # quality flag on day 3
        path.write_text("".join(line) + "\n" + dly_line("USW00000001", 2023, 7, "PRCP", values) + "\n")
        out = build_exposure.read_dly(path, "USW00000001", "TMAX")
        assert out[date(2023, 7, 1)] == 300
        assert date(2023, 7, 2) not in out and date(2023, 7, 3) not in out
        assert len(out) == 29


def synthetic(seed=1):
    """Heat drives visits mainly through the most vulnerable, populous county in each region."""
    rng = np.random.default_rng(seed)
    rows, outcome = [], []
    for region, spec in REGIONS.items():
        base = {"Gulf South": 33, "Southeast": 32, "Great Lakes": 28, "Southwest and Pacific": 36}[region]
        for first, last in (TRAIN_SEASON, TEST_SEASON):
            days = pd.date_range(first, last)
            common = rng.normal(0, 2, len(days)).cumsum() * 0.3
            local = {s[1]: rng.normal(0, 2, len(days)) for s in spec["stations"]}
            for i, (city, station, fips) in enumerate(spec["stations"]):
                svi, pop = (0.95, 4_000_000) if i == 0 else (0.3, 900_000)
                for j, day in enumerate(days):
                    tmax = base + common[j] + local[station][j] + 3 * math.sin(j / 25)
                    rows.append([region, spec["hhs"], city, station, fips, city, pop, svi, day.date(),
                                 round(tmax, 1), round(tmax - 9, 1)])
            hot = np.array([local[spec["stations"][0][1]][j] + common[j] for j in range(len(days))])
            rate = np.exp(5 + 0.35 * hot + rng.normal(0, 0.15, len(days)))
            outcome += [{"date": d.date(), "hhs": spec["hhs"], "rate": r} for d, r in zip(days, rate)]
    cols = ["region", "hhs", "city", "station", "fips", "county", "population", "svi", "date", "tmax_c", "tmin_c"]
    return pd.DataFrame(rows, columns=cols), pd.DataFrame(outcome)


def test_pipeline():
    exposure, outcomes = synthetic()
    exposure.loc[5, "tmax_c"] = np.nan  # a missing reading must not break weighting
    daily = evaluate.scores(exposure)
    assert len(daily) == 4 * (153 + 153)
    assert daily.loc[daily["season"] == "train", "integrated"].notna().all()
    limits = evaluate.thresholds(daily)
    train = daily[daily["season"] == "train"]
    for region, spec in limits.items():
        counts = [int((train.loc[train.region == region, s] >= spec[s]).sum()) for s in evaluate.SCREENS]
        assert max(counts) - min(counts) <= 2, (region, counts)  # equal alert budgets (ties aside)
        assert spec["budget"] == math.ceil(0.10 * 152)  # duration needs the prior day, so day 1 drops
    daily, _ = evaluate.label_outcomes(daily, outcomes)
    results = evaluate.evaluate(daily, limits)
    assert len(results) == 16
    assert results[["precision", "sensitivity", "auc"]].dropna().apply(lambda c: c.between(0, 1).all()).all()
    integ = results[results.screen == "integrated"].set_index("region")
    base = results[results.screen == "baseline"].set_index("region")
    assert (integ["auc"] > base["auc"]).sum() >= 3  # the synthetic signal favors vulnerability weighting
    loro = evaluate.leave_one_region_out(daily)
    assert set(loro["held_out"]) == set(REGIONS)
    assert loro["brier"].between(0, 1).all()


def test_lag_matching():
    group = pd.DataFrame({"date": pd.date_range("2024-07-01", periods=5),
                          "elevated": [False, False, True, False, False], "rate": [1.0] * 5})
    flag = pd.Series([False, True, False, False, True])
    out = evaluate.classify(group, flag)
    assert out == {"flags": 2, "elevated_days": 1, "true_flags": 1, "false_alerts": 1,
                   "precision": 0.5, "sensitivity": 1.0}


def test_auc():
    assert evaluate.auc(pd.Series([1, 2, 3, 4]), pd.Series([0, 0, 1, 1])) == 1.0
    assert evaluate.auc(pd.Series([4, 3, 2, 1]), pd.Series([0, 0, 1, 1])) == 0.0


if __name__ == "__main__":
    for test in (test_read_dly, test_pipeline, test_lag_matching, test_auc):
        test()
        print("passed", test.__name__)
