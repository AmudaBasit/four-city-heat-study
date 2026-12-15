# Pre-registered protocol: heat screens and heat-related illness ED visits

Author: Basit Amuda. Status: written December 2026, before any 2024 outcome data were examined.
Register this file (Zenodo or OSF) together with the commit hash of `validation/config.py` and
`validation/evaluate.py` before running the 2024 test.

## Question

Do days flagged by a heat screen coincide with higher heat-related illness (HRI) emergency department (ED)
visit rates, and does weighting heat by county social vulnerability improve on a temperature-only screen?

## Hypotheses

- **H1.** In each region, days flagged by the integrated screen have a higher HRI ED visit rate than
  unflagged days (rate ratio with a 95% confidence interval above 1).
- **H2.** At an equal alert budget, the integrated screen has both higher precision and higher
  sensitivity than the temperature-only screen in at least three of four regions.
- **H3.** A score-to-probability model fitted on three regions keeps useful discrimination (AUC) and
  calibration (slope near 1) in the held-out fourth region.

## Data

| Role | Source | Unit |
| --- | --- | --- |
| Outcome | CDC Heat & Health Tracker (NSSP), HRI ED visits per 100,000 ED visits | HHS region, day |
| Exposure | NOAA GHCN-Daily TMAX and TMIN, 16 airport stations (`config.py`) | Station, day |
| Weights | CDC/ATSDR SVI 2022 county overall rank (RPL_THEMES) and population (E_TOTPOP) | County |

Seasons: training May 1 to September 30, 2023; testing May 1 to September 30, 2024.
Regions: HHS 4, 5, 6 and 9, each represented by four metro stations (`config.py`).

## Screens (scores computed daily per region)

1. **Temperature-only baseline:** population-weighted daily maximum temperature.
2. **Heat-duration:** mean of standardized population-weighted maximum, minimum, and previous-day maximum.
3. **Integrated:** each station's standardized maximum, weighted by county population times SVI rank.
4. **Fixed 35 °C:** the four-city study's cutoff, reported descriptively and not used in H2.

Standardization uses each region's or station's 2023 mean and standard deviation.

## Alert budget and outcome

- Screens 1 to 3 flag a day when the score reaches the region's 2023 top-10% threshold (equal alert budgets).
  Thresholds are frozen after the 2023 run and applied unchanged to 2024.
- An elevated-visit day is a day whose rate exceeds the region's 2023 90th percentile.
- A flag on day d is a true flag if day d or d + 1 is elevated; an elevated day is detected if it or the
  prior day is flagged.

## Metrics and models

Precision, sensitivity, false alerts and AUC for every screen and region in 2024. The rate ratio for
flagged vs unflagged days comes from a quasi-Poisson model of the daily rate with day of week and a
quadratic season trend. Leave-one-region-out logistic models give the Brier score, AUC and calibration slope.

## Decision rules

- A screen that flags no 2024 days in a region has undefined precision; that region counts as not
  supporting H2.
- All pre-specified results are reported, including null and negative ones.
- Any change after registration is listed as a deviation with its reason and date.

## Change made before registration

The design draft anchored the alert budget to the number of days the 35 °C cutoff flags. Testing on
synthetic data showed that this cutoff flags nearly every day in hot regions, leaving no meaningful
budget. Before any outcome data were examined, the budget was fixed at 10% of training days for every
compared screen, matching the 90th-percentile outcome definition.

## Limits

Regional outcomes are compared with four-metro exposures; county SVI is static; observed rather than
forecast weather is used, so the study measures detection, not lead time. The work began in December 2026
and is described with that date in every release.
