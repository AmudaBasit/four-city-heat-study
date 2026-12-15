"""Score three heat screens and evaluate them against heat-related illness ED visit rates by HHS region.

Outcome input: a CSV with columns date (YYYY-MM-DD), hhs (1-10) and rate (heat-related illness ED visits
per 100,000 ED visits), exported from the CDC Heat & Health Tracker for May-September 2023 and 2024.
"""
import argparse
import math
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf

from config import (ALERT_BUDGET_SHARE, BASELINE_CUTOFF_C, ELEVATED_QUANTILE, LAG_DAYS, REGIONS,
                    TEST_SEASON, TRAIN_SEASON)

ROOT = Path(__file__).resolve().parent.parent
SCREENS = ("baseline", "duration", "integrated")  # compared at equal alert budgets
REPORTED = SCREENS + ("fixed_35c",)


def season_of(dates):
    train = (dates >= pd.Timestamp(TRAIN_SEASON[0])) & (dates <= pd.Timestamp(TRAIN_SEASON[1]))
    test = (dates >= pd.Timestamp(TEST_SEASON[0])) & (dates <= pd.Timestamp(TEST_SEASON[1]))
    return np.select([train, test], ["train", "test"], "other")


def weighted(group, column, weight):
    valid = group[column].notna()
    if not valid.any():
        return np.nan
    w = group.loc[valid, weight]
    return float((group.loc[valid, column] * w).sum() / w.sum())


def scores(exposure):
    """Return one row per region-day with the three screen scores."""
    data = exposure.copy()
    data["date"] = pd.to_datetime(data["date"])
    data["season"] = season_of(data["date"])
    train = data[data["season"] == "train"]
    stats = train.groupby("station")["tmax_c"].agg(["mean", "std"])
    data["z_station"] = (data["tmax_c"] - data["station"].map(stats["mean"])) / data["station"].map(stats["std"])
    data["vuln_weight"] = data["population"] * data["svi"]
    rows = []
    for (region, day), group in data.groupby(["region", "date"], sort=True):
        rows.append({
            "region": region, "hhs": int(group["hhs"].iloc[0]), "date": day, "season": group["season"].iloc[0],
            "tmax_w": weighted(group, "tmax_c", "population"),
            "tmin_w": weighted(group, "tmin_c", "population"),
            "integrated": weighted(group, "z_station", "vuln_weight"),
        })
    daily = pd.DataFrame(rows).sort_values(["region", "date"])
    daily["baseline"] = daily["tmax_w"]
    parts = []
    for _, group in daily.groupby("region", sort=False):
        group = group.copy()
        ref = group[group["season"] == "train"]
        z_max = (group["tmax_w"] - ref["tmax_w"].mean()) / ref["tmax_w"].std()
        z_min = (group["tmin_w"] - ref["tmin_w"].mean()) / ref["tmin_w"].std()
        lagged = z_max.where(group["date"].diff().dt.days.eq(1)).shift(1)
        group["duration"] = pd.concat([z_max, z_min, lagged], axis=1).mean(axis=1, skipna=False)
        parts.append(group)
    return pd.concat(parts, ignore_index=True)


def thresholds(daily):
    """Equal alert budgets: each compared screen flags its top ALERT_BUDGET_SHARE of training days."""
    result = {}
    for region, group in daily[daily["season"] == "train"].groupby("region"):
        valid = group.dropna(subset=list(SCREENS))
        budget = math.ceil(ALERT_BUDGET_SHARE * len(valid))
        result[region] = {"budget": budget, "fixed_35c": BASELINE_CUTOFF_C}
        for screen in SCREENS:
            result[region][screen] = float(valid[screen].nlargest(budget).min())
    return result


def label_outcomes(daily, outcomes):
    outcomes = outcomes.assign(date=pd.to_datetime(outcomes["date"]), hhs=outcomes["hhs"].astype(int))
    merged = daily.merge(outcomes[["date", "hhs", "rate"]], on=["date", "hhs"], how="left")
    cut = merged[merged["season"] == "train"].groupby("region")["rate"].quantile(ELEVATED_QUANTILE)
    merged["elevated"] = (merged["rate"] > merged["region"].map(cut)).astype("boolean")
    merged.loc[merged["rate"].isna(), "elevated"] = pd.NA
    return merged, cut.to_dict()


def auc(score, outcome):
    keep = score.notna() & outcome.notna()
    s, y = score[keep], outcome[keep].astype(bool)
    pos, neg = int(y.sum()), int((~y).sum())
    if pos == 0 or neg == 0:
        return np.nan
    ranks = s.rank()
    return float((ranks[y].sum() - pos * (pos + 1) / 2) / (pos * neg))


def classify(group, flag):
    """Sensitivity, precision and false alerts with a LAG_DAYS matching window."""
    elevated = group["elevated"].astype("boolean")
    hit_ahead = elevated.copy().fillna(False)
    for lag in range(1, LAG_DAYS + 1):
        hit_ahead = hit_ahead | elevated.shift(-lag).fillna(False)
    caught = flag.copy()
    for lag in range(1, LAG_DAYS + 1):
        caught = caught | flag.shift(lag, fill_value=False)
    flags, events = int(flag.sum()), int(elevated.fillna(False).sum())
    true_flags = int((flag & hit_ahead).sum())
    detected = int((elevated.fillna(False) & caught).sum())
    return {
        "flags": flags, "elevated_days": events, "true_flags": true_flags, "false_alerts": flags - true_flags,
        "precision": true_flags / flags if flags else np.nan,
        "sensitivity": detected / events if events else np.nan,
    }


def rate_ratio(group, flag):
    frame = group.assign(flag=flag.astype(int), dow=group["date"].dt.dayofweek,
                         t=(group["date"] - group["date"].min()).dt.days / 100).dropna(subset=["rate"])
    if frame["flag"].nunique() < 2:
        return np.nan, np.nan, np.nan
    fit = smf.glm("rate ~ flag + C(dow) + t + I(t**2)", frame, family=sm.families.Poisson()).fit(scale="X2")
    est, se = fit.params["flag"], fit.bse["flag"]
    return float(np.exp(est)), float(np.exp(est - 1.96 * se)), float(np.exp(est + 1.96 * se))


def evaluate(daily, limits):
    rows = []
    for region, group in daily[daily["season"] == "test"].groupby("region"):
        group = group.sort_values("date").reset_index(drop=True)
        for screen in REPORTED:
            column = "baseline" if screen == "fixed_35c" else screen
            flag = (group[column] >= limits[region][screen]).fillna(False)
            rr, low, high = rate_ratio(group, flag)
            rows.append({"region": region, "screen": screen, "threshold": limits[region][screen],
                         **classify(group, flag), "auc": auc(group[column], group["elevated"]),
                         "rate_ratio": rr, "rr_low": low, "rr_high": high})
    return pd.DataFrame(rows)


def leave_one_region_out(daily):
    """Fit score-to-probability on three regions, check discrimination and calibration on the fourth."""
    data = daily.dropna(subset=["elevated"]).copy()
    data["elevated"] = data["elevated"].astype(int)
    for screen in SCREENS:
        ref = data[data["season"] == "train"].groupby("region")[screen].agg(["mean", "std"])
        data[f"{screen}_z"] = (data[screen] - data["region"].map(ref["mean"])) / data["region"].map(ref["std"])
    rows = []
    for held in REGIONS:
        fit_rows, test_rows = data[data["region"] != held], data[data["region"] == held]
        for screen in SCREENS:
            column = f"{screen}_z"
            fit_frame, test_frame = fit_rows.dropna(subset=[column]), test_rows.dropna(subset=[column])
            if test_frame.empty or test_frame["elevated"].nunique() < 2:
                continue
            model = sm.Logit(fit_frame["elevated"], sm.add_constant(fit_frame[[column]])).fit(disp=False)
            prob = model.predict(sm.add_constant(test_frame[[column]], has_constant="add"))
            logit = np.log(prob.clip(1e-6, 1 - 1e-6) / (1 - prob.clip(1e-6, 1 - 1e-6)))
            slope = sm.Logit(test_frame["elevated"], sm.add_constant(logit)).fit(disp=False).params.iloc[1]
            rows.append({"held_out": held, "screen": screen,
                         "brier": float(((prob - test_frame["elevated"]) ** 2).mean()),
                         "auc": auc(prob, test_frame["elevated"]), "calibration_slope": float(slope)})
    return pd.DataFrame(rows)


def hypotheses(results):
    base = results[results["screen"] == "baseline"].set_index("region")
    integ = results[results["screen"] == "integrated"].set_index("region")
    h1 = {region: bool(row["rr_low"] > 1) for region, row in results[results["screen"] == "integrated"]
          .set_index("region").iterrows()}
    better = (integ["precision"] > base["precision"]) & (integ["sensitivity"] > base["sensitivity"])
    return {"H1_flagged_days_higher_rate": h1,
            "H2_integrated_beats_baseline_regions": int(better.sum()),
            "H2_supported": bool(better.sum() >= 3)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exposure", type=Path, default=ROOT / "data" / "validation" / "exposure.csv")
    parser.add_argument("--outcomes", type=Path, default=ROOT / "data" / "validation" / "hri_region_daily.csv")
    parser.add_argument("--outdir", type=Path, default=ROOT / "data" / "validation" / "results")
    args = parser.parse_args()
    daily = scores(pd.read_csv(args.exposure, dtype={"fips": str}))
    limits = thresholds(daily)
    daily, cuts = label_outcomes(daily, pd.read_csv(args.outcomes))
    results = evaluate(daily, limits)
    loro = leave_one_region_out(daily)
    verdict = hypotheses(results)
    args.outdir.mkdir(parents=True, exist_ok=True)
    daily.to_csv(args.outdir / "region_days.csv", index=False)
    results.to_csv(args.outdir / "screen_results.csv", index=False)
    loro.to_csv(args.outdir / "leave_one_region_out.csv", index=False)
    pd.DataFrame([{"region": r, **v, "elevated_cut": cuts.get(r)} for r, v in limits.items()]) \
        .to_csv(args.outdir / "thresholds.csv", index=False)
    with (args.outdir / "summary.md").open("w", encoding="utf8") as out:
        out.write("# Validation results (2024 test season)\n\n")
        out.write("```\n" + results.round(3).to_string(index=False) + "\n```\n\n")
        out.write("## Leave-one-region-out calibration\n\n```\n" + loro.round(3).to_string(index=False) + "\n```\n\n")
        out.write("## Pre-specified hypotheses\n\n" + "\n".join(f"- {k}: {v}" for k, v in verdict.items()) + "\n")
    print(results.round(3).to_string(index=False))
    print(verdict)


if __name__ == "__main__":
    main()
