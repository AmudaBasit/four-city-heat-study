# Validation study: heat screens vs heat-related illness ED visits

Tests whether the four-city heat screen, extended to four HHS regions and 16 stations, tracks heat-related
illness emergency visits, and whether vulnerability weighting improves on temperature alone.
See `PROTOCOL.md` for hypotheses and decision rules. Register it before step 3.

## Steps

```sh
python -m pip install -r validation/requirements.txt

# 1. Tests on synthetic data (no downloads)
cd validation && python test_validation.py && cd ..

# 2. Exposure table: downloads 16 GHCN-Daily station files and the 2022 SVI county table
python validation/build_exposure.py --fetch

# 3. Outcomes: export daily (or weekly) HRI ED visit rates for HHS regions 4, 5, 6 and 9,
#    May-September 2023 and 2024, from the CDC Heat & Health Tracker, and save as
#    data/validation/hri_region_daily.csv with columns: date,hhs,rate

# 4. Evaluation
python validation/evaluate.py
```

Results go to `data/validation/results/`: `screen_results.csv`, `leave_one_region_out.csv`,
`thresholds.csv`, `region_days.csv` and `summary.md`.

The pipeline expects daily rates. If the tracker provides only weekly rates, the screens must be
aggregated to weeks before evaluation; make that change and record it in `PROTOCOL.md` before step 4.
