"""Stage 2: temporal holdout and rolling-origin cross-validation for weekly dengue counts.

Requires the validated Stage 1 panel (with 'date' Monday timestamps).
No model fitting, feature engineering, or test-set scoring takes place here.
"""
from dataclasses import dataclass
import pandas as pd


@dataclass(frozen=True)
class TimeSplit:
    development: pd.DataFrame
    test: pd.DataFrame
    test_start: pd.Timestamp


@dataclass(frozen=True)
class TimeFold:
    number: int
    train_dates: pd.DatetimeIndex
    validation_dates: pd.DatetimeIndex


def _weekly_dates(panel: pd.DataFrame) -> pd.DatetimeIndex:
    if not {'division', 'date', 'weekly_patients'}.issubset(panel.columns):
        raise ValueError("Panel needs division, date, and weekly_patients columns")
    if panel[['division', 'date']].isna().any().any():
        raise ValueError("Missing division/date values")
    if panel.duplicated(['division', 'date']).any():
        raise ValueError("Duplicate division/date pairs")
    if not pd.api.types.is_datetime64_any_dtype(panel['date']):
        raise TypeError("date must be datetime64; use prepare_weekly_panel() first")
    dates = pd.DatetimeIndex(sorted(panel['date'].unique()))
    if not dates.equals(pd.date_range(dates.min(), dates.max(), freq='W-MON')):
        raise ValueError('Expected consecutive Monday-based weeks')
    for name, group in panel.groupby('division'):
        group_dates = pd.DatetimeIndex(sorted(group['date'].unique()))
        if not group_dates.equals(dates):
            raise ValueError(f'{name}: missing or misaligned weeks')
    return dates


def chronological_holdout(panel: pd.DataFrame, test_start='2025-01-01') -> TimeSplit:
    """Reserve full calendar-year 2025 observations from model selection."""
    dates = _weekly_dates(panel)
    test_start = pd.Timestamp(test_start)
    dev_dates = dates[dates < test_start]
    test_dates = dates[dates >= test_start]
    if len(dev_dates) < 2 or len(test_dates) < 1:
        raise ValueError('Need at least two development weeks and one test week')
    return TimeSplit(
        development=panel.loc[panel['date'] < test_start].copy(),
        test=panel.loc[panel['date'] >= test_start].copy(),
        test_start=test_start,
    )


def expanding_window_folds(development: pd.DataFrame, *,
                           initial_train_weeks=104, validation_weeks=12,
                           n_splits=4) -> list[TimeFold]:
    """Make nonoverlapping, chronologically expanding validation blocks.

    Does NOT shuffle or use test rows. Unused tail of development is allowed.
    """
    dates = _weekly_dates(development)
    if min(initial_train_weeks, validation_weeks, n_splits) < 1:
        raise ValueError('Window sizes and n_splits must be positive')
    if initial_train_weeks + validation_weeks * n_splits > len(dates):
        raise ValueError('Not enough development weeks for requested folds')
    folds = []
    for i in range(n_splits):
        stop = initial_train_weeks + i * validation_weeks
        folds.append(TimeFold(
            number=i + 1,
            train_dates=dates[:stop],
            validation_dates=dates[stop:stop + validation_weeks],
        ))
    return folds


def rolling_origin_schedule(fold: TimeFold, horizons=(2, 3, 4, 5, 6)) -> pd.DataFrame:
    """Return leakage-safe (forecast-origin, target-date, horizon) rows.

    Actual outcomes up through the forecast origin may be used to refit at
    each rolling origin. Forecast-period observations must NEVER be used.
    Targets remain within the fold's validation block.
    """
    hs = sorted(set(int(h) for h in horizons))
    if not hs or any(h < 1 for h in hs):
        raise ValueError('Forecast horizons must be positive integers')
    if max(hs) > len(fold.validation_dates):
        raise ValueError('Validation block shorter than largest forecast horizon')
    all_dates = fold.train_dates.append(fold.validation_dates)
    first_validation_pos = len(fold.train_dates)
    rows = []
    # Origins begin at the last training week, then move one week at a time.
    # Forecast targets must be within the validation block.
    for origin_idx in range(first_validation_pos - 1, len(all_dates)):
        for h in hs:
            target_idx = origin_idx + h
            if first_validation_pos <= target_idx < len(all_dates):
                rows.append({
                    'fold': fold.number,
                    'origin_date': all_dates[origin_idx],
                    'target_date': all_dates[target_idx],
                    'horizon_weeks': h,
                })
    result = pd.DataFrame(rows)
    return result.sort_values(['horizon_weeks', 'origin_date']).reset_index(drop=True)


def test_origin_schedule(development: pd.DataFrame, test: pd.DataFrame,
                         horizons=(2, 3, 4, 5, 6)) -> pd.DataFrame:
    """Create rolling-origin evaluation plan for test only AFTER tuning is frozen.

    Test observations before each origin are allowed as newly observed history;
    target-week and later data must not be used to predict that target.
    """
    dev_dates, test_dates = _weekly_dates(development), _weekly_dates(test)
    fold = TimeFold(0, dev_dates, test_dates)
    result = rolling_origin_schedule(fold, horizons)
    return result.drop(columns=['fold'])
