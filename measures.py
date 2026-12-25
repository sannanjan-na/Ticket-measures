"""Five complaint measures for KJSL. All calculations live in this module only."""
import re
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


def clean_zone(value):
    """ZONE 1 / Zone 1 / Z-01 -> 'ZONE 1'; ZONE-4 / Z-04 -> 'ZONE 4'; blank -> 'UNKNOWN'."""
    if pd.isna(value):
        return "UNKNOWN"
    m = re.match(r"^(?:ZONE|Z)[\s-]*0*(\d+)([A-Z]?)$", str(value).strip().upper())
    return f"ZONE {int(m.group(1))}{m.group(2)}" if m else "UNKNOWN"


def prepare(raw):
    """Turn the raw 'complaints' table into the clean frame the measures use."""
    df = pd.DataFrame({
        "comp_no": raw["COMP_NO"],
        "comp_type": raw["COMP_TYPE"].str.strip().str.upper().map(TYPE_MAP),
        "opened": parse_dates(raw["REG_DT"]),
        "closed": parse_dates(raw["CLOSE_DT"]),
        "status": raw["STATUS"].str.strip().str.upper(),
        "zone": raw["ZONE"].map(clean_zone),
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


def _find_col(df, word):
    """Find the column whose name contains the word (case ignored)."""
    for c in df.columns:
        if word in c.lower():
            return c
    raise KeyError(f"No column with '{word}' in {list(df.columns)}")


def summer_no_water_by_zone(df, start="2026-04-01", end="2026-06-30"):
    """Number of NO WATER complaints per zone, registered from start to end (inclusive)."""
    d = df[(df["comp_type"] == "NO WATER")
           & (df["opened"] >= pd.Timestamp(start))
           & (df["opened"] < pd.Timestamp(end) + pd.Timedelta(days=1))]
    return d.groupby("zone").size().rename("no_water_complaints")


def tankers_by_zone(tanker_log, start="2026-04-01", end="2026-06-30"):
    """Tankers sent per zone from the tanker log (one row per trip).
    Columns are found by name: one containing 'date', 'zone' and 'tanker'."""
    date_c = _find_col(tanker_log, "date")
    zone_c = _find_col(tanker_log, "zone")
    num_c = _find_col(tanker_log, "tanker")
    t = pd.DataFrame({
        "date": pd.to_datetime(tanker_log[date_c], dayfirst=True, errors="coerce"),
        "zone": tanker_log[zone_c].map(clean_zone),
        "n": pd.to_numeric(tanker_log[num_c], errors="coerce"),
    })
    t = t[(t["date"] >= pd.Timestamp(start))
          & (t["date"] < pd.Timestamp(end) + pd.Timedelta(days=1))]
    return t.groupby("zone")["n"].sum().rename("tankers_sent")


def summer_preparedness(df, tanker_log, start="2026-04-01", end="2026-06-30"):
    """One table: per zone, no-water complaints and tankers sent, most complaints first."""
    out = pd.concat([summer_no_water_by_zone(df, start, end),
                     tankers_by_zone(tanker_log, start, end)], axis=1).fillna(0)
    out = out.astype(int).reset_index().rename(columns={"index": "zone"})
    return out.sort_values("no_water_complaints", ascending=False).reset_index(drop=True)
