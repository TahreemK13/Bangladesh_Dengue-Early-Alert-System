"""Division alert from the district hospital file.

Will a division's weekly admissions be at or above its action threshold
2, 4, and 6 weeks ahead? The primary forecast is one L2 logistic shared
across divisions, with one adjustment per division. Its penalty and warning
cutoff are chosen on earlier seasons so false alarms stay at or under the
threshold rule. A negative binomial, with the same lags, season, and
division adjustment, estimates outbreak size and saline. Districts are
grouped by when their season rises. Weather is not used.

A season is scored only with a model trained on earlier seasons. A training
label that would fall in the next season is dropped. 2026 is scored after
those choices. Later years are forecast the same way but are not scored.

Daily division totals read from new DGHS reports (data/live/division_daily.csv,
written by Source/live/fetch_dghs.py) extend the district file once it ends.
"""

from __future__ import annotations

import json
from calendar import month_name
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy.stats import nbinom, poisson
from sklearn.cluster import KMeans
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "data" / "raw" / "cases" / "dengue_district_daily_2022_2026.csv"
KAGGLE = ROOT / "data" / "raw" / "cases" / "kaggle_daily_division_2022_2025.csv"
LIVE = ROOT / "data" / "live" / "division_daily.csv"
OUT = ROOT / "data" / "processed" / "district_forecast.json"

FLOOR = 20
ACTIVE = 5
CHOOSE_YEARS = (2023, 2024, 2025)
HOLDOUT_YEAR = 2026
HORIZONS = (2, 4, 6)

CASE_FEATURES = ["level", "growth", "distance", "sin", "cos"]
DISTRICT_FEATURES = CASE_FEATURES + ["top_share", "spread", "deaths", "load"]
PENALTIES = (0.1, 0.3, 1.0, 3.0, 10.0)
CUTOFFS = (0.3, 0.4, 0.5, 0.6, 0.7, 0.8)
STAY_DAYS = 4.9
LITRES_PER_DAY = 2.5
SCORE_YEARS = (2023, 2024, 2025, 2026)


def monday_of(dates: pd.Series) -> pd.Series:
    return dates - pd.to_timedelta(dates.dt.dayofweek, unit="D")


def weekly_rates(daily: pd.DataFrame) -> pd.DataFrame:
    """Calendar-month admissions, scaled to a week. Missing days are not filled."""
    known = daily.dropna(subset=["new_total_24h"]).copy()
    known["year"] = known["date"].dt.year
    known["month"] = known["date"].dt.month
    g = known.groupby(["division", "year", "month"], as_index=False).agg(
        total=("new_total_24h", "sum"), n=("new_total_24h", "size")
    )
    days = g.apply(lambda r: pd.Timestamp(int(r.year), int(r.month), 1).days_in_month, axis=1)
    # A month with more than three unreported days is left out of the median.
    g = g.loc[g["n"] >= days - 3].copy()
    g["rate"] = g["total"] * 7.0 / g["n"]
    return g


def thresholds_for(weeks: pd.Series, division: str, rates: pd.DataFrame) -> np.ndarray:
    hist = rates.loc[rates["division"] == division]
    out = np.empty(len(weeks), dtype=float)
    for i, w in enumerate(weeks):
        prior = hist.loc[(hist["month"] == w.month) & (hist["year"] < w.year), "rate"]
        base = float(prior.median()) if len(prior) else 0.0
        out[i] = float(max(FLOOR, int(round(1.5 * base))))
    return out


def mean_line_for(weeks: pd.Series, division: str, rates: pd.DataFrame) -> np.ndarray:
    """The Sri Lanka rule as written, 1.5 times the mean. Drawn for comparison only."""
    hist = rates.loc[rates["division"] == division]
    out = np.empty(len(weeks), dtype=float)
    for i, w in enumerate(weeks):
        prior = hist.loc[(hist["month"] == w.month) & (hist["year"] < w.year), "rate"]
        base = float(prior.mean()) if len(prior) else 0.0
        out[i] = float(max(FLOOR, int(round(1.5 * base))))
    return out


def load_live(after: pd.Timestamp) -> pd.DataFrame:
    """Division totals from DGHS reports dated after the district file ends."""
    cols = ["division", "date", "new_total_24h", "cum_admitted"]
    if not LIVE.exists():
        return pd.DataFrame({c: pd.Series(dtype="datetime64[ns]" if c == "date" else float) for c in cols})
    live = pd.read_csv(LIVE, parse_dates=["date"])
    return live.loc[live["date"] > after, cols]


def add_live_weeks(div: pd.DataFrame, daily: pd.DataFrame, live: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Add weeks that contain live days. Weeks made only of district rows are left as they were."""
    if live.empty:
        return div, daily
    daily = pd.concat([daily, live[daily.columns]], ignore_index=True)
    touched = set(monday_of(live["date"]))
    part = daily.assign(monday=monday_of(daily["date"]))
    part = part.loc[part["monday"].isin(touched)].dropna(subset=["new_total_24h"])
    rows = []
    for (division, monday), g in part.groupby(["division", "monday"]):
        n = len(g)
        cases = float(g["new_total_24h"].sum()) * 7.0 / n if n >= 6 else np.nan
        rows.append({"division": division, "monday": monday, "cases": cases})
    keep = div.loc[~div["monday"].isin(touched)]
    return pd.concat([keep, pd.DataFrame(rows)], ignore_index=True), daily


def load_weekly(frame: pd.DataFrame | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    df = frame.copy() if frame is not None else pd.read_csv(SRC, parse_dates=["date"])
    if not np.issubdtype(df["date"].dtype, np.datetime64):
        df["date"] = pd.to_datetime(df["date"])
    df["division"] = df["division"].str.strip()
    df["region"] = df["region"].str.strip()
    df = df.sort_values(["region", "date"])
    df["year"] = df["date"].dt.year
    inc = df.groupby(["region", "year"], sort=False)["cum_deaths"].diff()
    inc = inc.fillna(df["cum_deaths"])
    df["deaths"] = inc.clip(lower=0)

    df["monday"] = monday_of(df["date"])
    parts = []
    for (region, division, monday), g in df.groupby(["region", "division", "monday"], sort=False):
        obs = g["new_total_24h"].notna()
        n = int(obs.sum())
        if n >= 6:
            cases = float(g.loc[obs, "new_total_24h"].sum()) * (7.0 / n)
        else:
            cases = np.nan
        deaths = float(g["deaths"].sum(min_count=1)) if g["deaths"].notna().any() else np.nan
        load_rows = g["currently_admitted"].dropna()
        load = float(load_rows.iloc[-1]) if len(load_rows) else np.nan
        parts.append((region, division, monday, cases, deaths, load))
    dist = pd.DataFrame(parts, columns=["region", "division", "monday", "cases", "deaths", "load"])

    div_rows = []
    for (division, monday), g in dist.groupby(["division", "monday"], sort=False):
        known = g["cases"].notna()
        cases = float(g.loc[known, "cases"].sum()) if known.any() else np.nan
        if cases and cases > 0:
            top_share = float(g.loc[known, "cases"].max()) / cases
        else:
            top_share = 0.0 if known.any() else np.nan
        n_reg = int(known.sum())
        spread = float((g.loc[known, "cases"] >= ACTIVE).sum()) / n_reg if n_reg else np.nan
        deaths = float(g["deaths"].sum(min_count=1)) if g["deaths"].notna().any() else np.nan
        load = float(g["load"].sum(min_count=1)) if g["load"].notna().any() else np.nan
        div_rows.append((division, monday, cases, top_share, spread, deaths, load))
    div = pd.DataFrame(
        div_rows,
        columns=["division", "monday", "cases", "top_share", "spread", "deaths", "load"],
    )

    daily = (
        df.groupby(["division", "date"], as_index=False)["new_total_24h"]
        .sum(min_count=1)
    )
    if frame is None:
        div, daily = add_live_weeks(div, daily, load_live(df["date"].max()))
    rates = weekly_rates(daily)
    frames = []
    for division, g in div.groupby("division"):
        g = g.sort_values("monday").copy()
        g["thr"] = thresholds_for(g["monday"], division, rates)
        g["mean_line"] = mean_line_for(g["monday"], division, rates)
        for h in HORIZONS:  # the line comes from the calendar, so it is known for weeks not reported yet
            g[f"t{h}"] = thresholds_for(g["monday"] + pd.to_timedelta(7 * h, unit="D"), division, rates)
        frames.append(g)
    return pd.concat(frames, ignore_index=True), dist


def design(div: pd.DataFrame) -> pd.DataFrame:
    frames = []
    for division, g in div.groupby("division"):
        g = g.sort_values("monday").copy()
        c = g["cases"].to_numpy(dtype=float)
        thr = g["thr"].to_numpy(dtype=float)
        deaths = g["deaths"].to_numpy(dtype=float)
        level = np.log1p(c)
        prev = np.roll(level, 2)
        prev[:2] = np.nan
        death_prev = np.roll(deaths, 1)
        death_prev[0] = np.nan
        woy = g["monday"].dt.isocalendar().week.astype(int).to_numpy()
        ang = 2 * np.pi * woy / 52.0
        g["level"] = level
        g["growth"] = level - prev
        g["distance"] = level - np.log1p(thr)
        g["sin"] = np.sin(ang)
        g["cos"] = np.cos(ang)
        g["deaths2"] = deaths + death_prev
        g["deaths"] = np.log1p(g["deaths2"])
        g["load"] = np.log1p(g["load"])
        for h in HORIZONS:
            fut_c = np.roll(c, -h)
            fut_t = g[f"t{h}"].to_numpy(dtype=float)
            fut_c[-h:] = np.nan
            y = np.where(np.isfinite(fut_c) & np.isfinite(fut_t), (fut_c >= fut_t).astype(float), np.nan)
            g[f"y{h}"] = y
            g[f"c{h}"] = fut_c
            g[f"out_year{h}"] = (g["monday"] + pd.to_timedelta(7 * h, unit="D")).dt.year
        g["year"] = g["monday"].dt.year
        frames.append(g)
    return pd.concat(frames, ignore_index=True)


def page_history() -> dict:
    """Months, year totals and end dates for the dashboard. Missing days are counted, not filled."""
    df = pd.read_csv(SRC, parse_dates=["date"])
    end = df["date"].max()
    daily = df.groupby(["division", "date"], as_index=False)["new_total_24h"].sum(min_count=1)
    live = load_live(end)
    if len(live):
        daily = pd.concat([daily, live[daily.columns]], ignore_index=True)
    daily = daily.dropna(subset=["new_total_24h"])
    months: dict[str, dict] = {}
    stamp = daily["date"].dt.strftime("%Y-%m")
    for (division, ym), g in daily.groupby(["division", stamp]):
        months.setdefault(division, {})[ym] = [int(g["new_total_24h"].sum()), int(len(g))]
    # The running total since 1 January carries the admissions from days with no surviving report.
    cum = df.dropna(subset=["cum_admitted"]).sort_values("date")
    last = cum.groupby([cum["date"].dt.year, "region"])["cum_admitted"].last()
    years = {int(y): int(v) for y, v in last.groupby(level=0).sum().items()}
    for year, g in live.groupby(live["date"].dt.year):
        years[int(year)] = int(g.loc[g["date"] == g["date"].max(), "cum_admitted"].sum())
    return {
        "months": months,
        "year_totals": years,
        "district_through": end.strftime("%Y-%m-%d"),
        "data_through": daily["date"].max().strftime("%Y-%m-%d"),
        "live_days": int(live["date"].nunique()),
    }


def add_division_adjustment(panel: pd.DataFrame) -> tuple[str, list[str]]:
    divisions = sorted(panel["division"].unique())
    reference = divisions[0]
    columns = []
    for name in divisions[1:]:
        column = f"div_{name}"
        panel[column] = (panel["division"] == name).astype(float)
        columns.append(column)
    return reference, columns



def main() -> None:
    from alert_methods import run
    div, dist = load_weekly()
    panel = design(div)
    run(panel, div, dist)


if __name__ == "__main__":
    main()
