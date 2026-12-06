"""Shared calculations for the app and report."""


def summarize(data, cutoff):
    data = data.assign(
        hot=data["tmax_tenths_c"].ge(cutoff * 10),
        tmax_c=data["tmax_tenths_c"] / 10,
    )
    index = ["city", "county", "station", "lat", "lon", "svi_2022"]
    result = data.groupby(index, sort=False, as_index=False).agg(
        calendar_days=("date", "size"),
        observed_days=("tmax_c", "count"),
        hot_days=("hot", "sum"),
        max_c=("tmax_c", "max"),
    )
    result["hot_pct"] = 100 * result["hot_days"] / result["observed_days"]
    return result
