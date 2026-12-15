"""Pre-specified study configuration. Freeze this file before the 2024 outcome data are examined."""
from datetime import date

TRAIN_SEASON = (date(2023, 5, 1), date(2023, 9, 30))
TEST_SEASON = (date(2024, 5, 1), date(2024, 9, 30))

# Each region pairs one HHS region (the outcome series) with four metro airport stations.
# Fields: city, GHCN-Daily station ID, host county FIPS used for SVI rank and population.
REGIONS = {
    "Gulf South": {"hhs": 6, "stations": [
        ("Houston", "USW00012960", "48201"),
        ("Dallas", "USW00003927", "48113"),
        ("San Antonio", "USW00012921", "48029"),
        ("New Orleans", "USW00012916", "22071"),
    ]},
    "Southeast": {"hhs": 4, "stations": [
        ("Miami", "USW00012839", "12086"),
        ("Atlanta", "USW00013874", "13121"),
        ("Tampa", "USW00012842", "12057"),
        ("Charlotte", "USW00013881", "37119"),
    ]},
    "Great Lakes": {"hhs": 5, "stations": [
        ("Detroit", "USW00094847", "26163"),
        ("Chicago", "USW00094846", "17031"),
        ("Columbus", "USW00014821", "39049"),
        ("Minneapolis", "USW00014922", "27053"),
    ]},
    "Southwest and Pacific": {"hhs": 9, "stations": [
        ("Phoenix", "USW00023183", "04013"),
        ("Los Angeles", "USW00023174", "06037"),
        ("Sacramento", "USW00023232", "06067"),
        ("Las Vegas", "USW00023169", "32003"),
    ]},
}

BASELINE_CUTOFF_C = 35.0       # fixed-cutoff screen from the four-city study, reported descriptively
ALERT_BUDGET_SHARE = 0.10       # each compared screen flags its top 10% of training days per region
ELEVATED_QUANTILE = 0.90        # elevated-visit day: above the region's training-season 90th percentile
LAG_DAYS = 1                    # a flag on day d matches an elevated day on d or d + 1
