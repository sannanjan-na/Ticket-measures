"""Five complaint measures for KJSL. All calculations live in this module only."""
import pandas as pd

TYPE_MAP = {
    "LEAKAGE": "LEAKAGE", "LEAK": "LEAKAGE", "LEAKAGE.": "LEAKAGE",
    "LEAKAGE - MAIN LINE": "LEAKAGE",
    "NO WATER": "NO WATER", "NO SUPPLY": "NO WATER", "NO WATER SUPPLY": "NO WATER",
    "LOW PRESSURE": "LOW PRESSURE", "LOW PR.": "LOW PRESSURE",
    "SEWER OVERFLOW": "SEWER OVERFLOW", "SEWERAGE OVERFLOW": "SEWER OVERFLOW",
    "CHAMBER OVERFLOW": "SEWER OVERFLOW",
    "CONTAMINATED WATER": "CONTAMINATED WATER",
    "METER FAULT": "METER FAULT",
}
DATE_FORMATS = ["%d-%m-%Y %H:%M", "%d/%m/%y %I:%M %p", "%Y-%m-%dT%H:%M:%S"]


def parse_dates(series):
    """Parse text dates that come in 3 different formats into real datetimes."""
    out = pd.Series(pd.NaT, index=series.index, dtype="datetime64[ns]")
    for fmt in DATE_FORMATS:
        out = out.fillna(pd.to_datetime(series, format=fmt, errors="coerce"))
    return out


def prepare(raw):
    """Turn the raw 'complaints' table into the clean frame the measures use."""
    df = pd.DataFrame({
        "comp_no": raw["COMP_NO"],
        "comp_type": raw["COMP_TYPE"].str.strip().str.upper().map(TYPE_MAP),
        "opened": parse_dates(raw["REG_DT"]),
        "closed": parse_dates(raw["CLOSE_DT"]),
        "status": raw["STATUS"].str.strip().str.upper(),
    })
    df["is_closed"] = df["status"].isin(["CLOSED", "RESOLVED"]) & df["closed"].notna()
    df["hours_to_close"] = (df["closed"] - df["opened"]).dt.total_seconds() / 3600
    return df


def _closed_hours(df):
    h = df.loc[df["is_closed"], "hours_to_close"].dropna()
    return h[h >= 0]  # close date before open date = bad data, skipped


def volume(df):
    """Total number of cases in the data."""
    return len(df)


def median_time_to_close(df):
    """Median (middle value) of the hours taken to close a case."""
    return _closed_hours(df).median()


def p90_time_to_close(df):
    """90th percentile of the hours taken to close a case:
    the time within which 90% of cases were closed."""
    return _closed_hours(df).quantile(0.9)


def open_backlog(df):
    """Number of cases that are still open (not closed yet)."""
    return int((~df["is_closed"]).sum())


def share_closed_within_allowed_time(df, targets):
    """Share (percentage) of closed cases closed within the allowed hours
    of their own complaint type. 'targets' has COMP_TYPE, TIME_ALLOWED_HRS."""
    allowed = targets.set_index("COMP_TYPE")["TIME_ALLOWED_HRS"]
    closed = df[df["is_closed"]].copy()
    closed["allowed"] = closed["comp_type"].map(allowed)
    closed = closed.dropna(subset=["allowed", "hours_to_close"])
    closed = closed[closed["hours_to_close"] >= 0]
    if closed.empty:
        return float("nan")
    return 100 * (closed["hours_to_close"] <= closed["allowed"]).mean()
