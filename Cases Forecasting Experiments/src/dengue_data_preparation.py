"""Stage 1: validate a complete-week dengue panel and prepare division time series."""
import numpy as np
import pandas as pd

DIVISIONS = (
    "Barishal", "Chattogram", "Dhaka", "Khulna",
    "Mymensingh", "Rajshahi", "Rangpur", "Sylhet",
)
REQUIRED_COLUMNS = (
    "division", "week", "weekly_patients", "days_observed",
    "avg_max_temp", "avg_min_temp", "avg_rainfall", "avg_humidity",
)
OPTIONAL_COLUMNS = ("total_rainfall",)


def prepare_weekly_panel(weekly_complete: pd.DataFrame) -> pd.DataFrame:
    """Return a validated panel with a Monday-based 'date' column; never impute gaps."""
    missing_cols = sorted(set(REQUIRED_COLUMNS) - set(weekly_complete.columns))
    if missing_cols:
        raise ValueError(f"Missing required columns: {missing_cols}")

    data = weekly_complete.copy()
    if data[list(REQUIRED_COLUMNS)].isna().any().any():
        cols = data[list(REQUIRED_COLUMNS)].columns[
            data[list(REQUIRED_COLUMNS)].isna().any()
        ].tolist()
        raise ValueError(f"Null values in required columns: {cols}")

    observed = set(data["division"].unique())
    if observed != set(DIVISIONS):
        raise ValueError(
            f"Division mismatch; missing={sorted(set(DIVISIONS)-observed)}, "
            f"unexpected={sorted(observed-set(DIVISIONS))}"
        )

    # The original aggregation produced Period('2022-01-03/2022-01-09', 'W-SUN').
    if not isinstance(data["week"].dtype, pd.PeriodDtype):
        raise TypeError("'week' must be a pandas Period dtype with freq='W-SUN'.")
    if data["week"].dtype.freq.name != "W-SUN":
        raise ValueError("Expected Monday-Sunday weeks (W-SUN).")

    if data.duplicated(["division", "week"]).any():
        examples = data.loc[data.duplicated(["division", "week"], keep=False),
                            ["division", "week"]].head().to_dict("records")
        raise ValueError(f"Duplicate division/week keys: {examples}")

    numeric = ["weekly_patients", "days_observed", "avg_max_temp",
               "avg_min_temp", "avg_rainfall", "avg_humidity"]
    numeric += [c for c in OPTIONAL_COLUMNS if c in data.columns]
    for col in numeric:
        if not pd.api.types.is_numeric_dtype(data[col]):
            raise TypeError(f"{col!r} must be numeric")
        if not np.isfinite(data[col].to_numpy(dtype=float)).all():
            raise ValueError(f"Non-finite values in {col!r}")

    if not (data["days_observed"] == 7).all():
        raise ValueError("Input must contain only complete seven-day weeks.")
    cases = data["weekly_patients"]
    if (cases < 0).any() or (cases % 1 != 0).any():
        raise ValueError("weekly_patients must be nonnegative whole numbers")
    if (data["avg_min_temp"] > data["avg_max_temp"]).any():
        raise ValueError("Average minimum temperature exceeds maximum")
    if (data["avg_rainfall"] < 0).any():
        raise ValueError("Negative average rainfall")
    if "total_rainfall" in data and (data["total_rainfall"] < 0).any():
        raise ValueError("Negative total rainfall")
    if (~data["avg_humidity"].between(0, 100)).any():
        raise ValueError("Average humidity outside 0-100%")

    data["date"] = data["week"].dt.start_time
    data = data.sort_values(["division", "date"]).reset_index(drop=True)

    # Validate every division's weekly index independently.
    for division, group in data.groupby("division", sort=False):
        expected = pd.date_range(group["date"].min(), group["date"].max(), freq="W-MON")
        missing_weeks = expected.difference(pd.DatetimeIndex(group["date"]))
        if len(missing_weeks):
            raise ValueError(f"{division}: missing weeks: {missing_weeks.strftime('%Y-%m-%d').tolist()}")

    # Models can then use the same temporal holdout dates across all divisions.
    dates_by_division = data.groupby("division")["date"].apply(tuple)
    if dates_by_division.nunique() != 1:
        raise ValueError("Division week ranges differ; align dates before model comparison")
    return data


def get_division_series(panel: pd.DataFrame, division: str) -> pd.DataFrame:
    """Return one division with a strictly weekly DatetimeIndex."""
    if division not in DIVISIONS:
        raise ValueError(f"Unknown division: {division}")
    result = panel.loc[panel["division"] == division].copy()
    if result.empty:
        raise ValueError(f"No observations for {division}")
    result = result.set_index("date").sort_index().drop(columns=["division", "week"])
    result = result.asfreq("W-MON")
    if result.isna().any().any():
        raise ValueError(f"{division}: missing observations after setting frequency")
    return result


def quality_summary(panel: pd.DataFrame) -> pd.DataFrame:
    """Small audit table to inspect coverage by division."""
    return (panel.groupby("division")
            .agg(first_week=("date", "min"), last_week=("date", "max"),
                 weeks=("date", "size"), total_cases=("weekly_patients", "sum"),
                 zero_case_weeks=("weekly_patients", lambda s: int((s == 0).sum())))
            .reset_index())
