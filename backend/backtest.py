"""Backtest the ARIMA Forecast against simple baselines on held-out Sales.

Each fold cuts a Product's Demand series at an origin day, forecasts from the
history up to that day exactly as the app does, and compares the forecast with
the Demand that actually followed. Several origins per Product (rolling origin)
keep one lucky or unlucky month from deciding the result.

The app's series ends yesterday and its Forecast starts tomorrow, skipping
today (see `FittedModel.forecast`). Folds mirror that: with history through
day T, every method forecasts days T+2 .. T+1+horizon.
"""
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Callable

import numpy as np
import pandas as pd

from forecasting import fit_best_arima

HORIZON_DAYS = 30
FOLDS = 4
FOLD_STEP_DAYS = 30
MOVING_AVERAGE_DAYS = 28
SEASON_DAYS = 7
# Today is skipped: history ends on T, the first forecast day is T+2.
SKIPPED_DAYS = 1

ARIMA = "arima"
NAIVE = "naive"
SEASONAL_NAIVE = "seasonal_naive"
MOVING_AVERAGE = "moving_average_28"
HISTORY_MEAN = "history_mean"
METHODS = (ARIMA, SEASONAL_NAIVE, MOVING_AVERAGE, HISTORY_MEAN, NAIVE)

METHOD_LABELS = {
    ARIMA: "ARIMA (the app's Forecast)",
    SEASONAL_NAIVE: "Seasonal naive (same weekday last week)",
    MOVING_AVERAGE: "28-day moving average",
    HISTORY_MEAN: "Historical mean (the app's fallback)",
    NAIVE: "Naive (last day repeated)",
}


def target_offsets(horizon: int) -> np.ndarray:
    """Days after the last history day that a forecast covers: 2 .. horizon + 1."""
    return np.arange(1, horizon + 1) + SKIPPED_DAYS


def baseline_forecasts(history: np.ndarray, horizon: int) -> dict[str, np.ndarray]:
    """Forecasts from the simple methods for the same days the app's Forecast covers."""
    history = np.asarray(history, dtype=float)
    offsets = target_offsets(horizon)
    last = len(history) - 1

    # Same weekday in the most recent week that is already in the history.
    weeks_back = np.ceil(offsets / SEASON_DAYS).astype(int)
    seasonal = history[last + offsets - SEASON_DAYS * weeks_back]

    return {
        NAIVE: np.full(horizon, history[-1]),
        SEASONAL_NAIVE: seasonal,
        MOVING_AVERAGE: np.full(horizon, history[-MOVING_AVERAGE_DAYS:].mean()),
        HISTORY_MEAN: np.full(horizon, history.mean()),
    }


@dataclass
class ArimaForecast:
    values: np.ndarray
    intervals: np.ndarray | None  # (horizon, 2) 95% bounds
    order: tuple[int, int, int] | None


def arima_forecast(history: pd.Series, horizon: int) -> ArimaForecast | None:
    """The app's Forecast: AIC grid search, then forecast from tomorrow. None when no fit is usable."""
    model = fit_best_arima(history)
    if model is None:
        return None
    values, intervals = model.forecast(horizon)
    return ArimaForecast(np.asarray(values), np.asarray(intervals), model.order)


def fold_origins(last_day: date, folds: int = FOLDS, horizon: int = HORIZON_DAYS,
                 step: int = FOLD_STEP_DAYS) -> list[date]:
    """Last history day of each fold, newest first, so every fold's targets end by `last_day`."""
    newest = last_day - timedelta(days=horizon + SKIPPED_DAYS)
    return [newest - timedelta(days=step * k) for k in range(folds)]


@dataclass
class Fold:
    product_code: str
    origin: date
    lead_time_days: int
    actual: np.ndarray
    forecasts: dict[str, np.ndarray]
    arima_intervals: np.ndarray | None = None
    arima_order: tuple[int, int, int] | None = None


def backtest_series(product_code: str, series: pd.Series, lead_time_days: int,
                    origins: list[date], horizon: int = HORIZON_DAYS,
                    forecaster: Callable[[pd.Series, int], ArimaForecast | None] = arima_forecast) -> list[Fold]:
    """One Fold per origin that has enough history before it and Demand after it.

    `series` is daily Demand indexed by day (as `forecasting.daily_demand` returns).
    A fold where ARIMA finds no usable fit is skipped, so every method is scored
    on the same days.
    """
    folds = []
    for origin in origins:
        history = series[series.index <= pd.Timestamp(origin)]
        targets = pd.Timestamp(origin) + pd.to_timedelta(target_offsets(horizon), unit="D")
        if len(history) < MOVING_AVERAGE_DAYS or targets[-1] > series.index[-1]:
            continue
        arima = forecaster(history, horizon)
        if arima is None:
            continue
        forecasts = baseline_forecasts(history.to_numpy(), horizon)
        forecasts[ARIMA] = arima.values
        folds.append(Fold(
            product_code=product_code,
            origin=origin,
            lead_time_days=lead_time_days,
            actual=series.reindex(targets, fill_value=0).to_numpy(dtype=float),
            forecasts=forecasts,
            arima_intervals=arima.intervals,
            arima_order=arima.order,
        ))
    return folds


# --- Scoring ------------------------------------------------------------------

def wape(forecast: np.ndarray, actual: np.ndarray) -> float:
    """Weighted absolute percentage error: total absolute error over total actual Demand.

    Unlike MAPE it is defined on days with zero Demand, and it weights each day
    by volume, so a slow seller's quiet day can't dominate.
    """
    total = float(np.sum(actual))
    return float(np.sum(np.abs(forecast - actual)) / total) if total > 0 else float("nan")


def bias(forecast: np.ndarray, actual: np.ndarray) -> float:
    """Signed total error over total actual Demand: above 0 over-forecasts, below 0 under-forecasts."""
    total = float(np.sum(actual))
    return float(np.sum(forecast - actual) / total) if total > 0 else float("nan")


def lead_time_error(forecast: np.ndarray, actual: np.ndarray, lead_time_days: int) -> float:
    """Absolute error of total Demand over the lead time, as a share of the actual total.

    This is the figure the Reorder Point is built on.
    """
    days = max(1, min(lead_time_days, len(actual)))
    total = float(np.sum(actual[:days]))
    if total <= 0:
        return float("nan")
    return abs(float(np.sum(forecast[:days])) - total) / total


def interval_coverage(intervals: np.ndarray, actual: np.ndarray) -> float:
    """Share of days whose actual Demand fell inside the forecast's 95% interval."""
    inside = (actual >= intervals[:, 0]) & (actual <= intervals[:, 1])
    return float(np.mean(inside))


@dataclass
class MethodScore:
    method: str
    wape: float
    bias: float
    lead_time_error: float  # mean over folds
    wins_vs_arima: int = 0  # folds where this method's WAPE beat ARIMA's (unused for ARIMA)


@dataclass
class Summary:
    folds: int
    products: int
    scores: list[MethodScore]                 # best (lowest WAPE) first
    arima_interval_coverage: float
    per_product: list[dict] = field(default_factory=list)


def summarize(folds: list[Fold]) -> Summary:
    """Pool every fold: WAPE and bias over all days, lead-time error averaged per fold."""
    if not folds:
        raise ValueError("no folds to summarize")
    actual = np.concatenate([f.actual for f in folds])
    scores = []
    for method in METHODS:
        forecast = np.concatenate([f.forecasts[method] for f in folds])
        lead_errors = [lead_time_error(f.forecasts[method], f.actual, f.lead_time_days) for f in folds]
        wins = sum(
            wape(f.forecasts[method], f.actual) < wape(f.forecasts[ARIMA], f.actual) for f in folds
        ) if method != ARIMA else 0
        scores.append(MethodScore(method, wape(forecast, actual), bias(forecast, actual),
                                  float(np.nanmean(lead_errors)), wins))
    scores.sort(key=lambda s: s.wape)

    covered = [f for f in folds if f.arima_intervals is not None]
    coverage = (float(np.mean([interval_coverage(f.arima_intervals, f.actual) for f in covered]))
                if covered else float("nan"))

    return Summary(
        folds=len(folds),
        products=len({f.product_code for f in folds}),
        scores=scores,
        arima_interval_coverage=coverage,
        per_product=_per_product(folds),
    )


def _per_product(folds: list[Fold]) -> list[dict]:
    rows = []
    for code in sorted({f.product_code for f in folds}):
        mine = [f for f in folds if f.product_code == code]
        actual = np.concatenate([f.actual for f in mine])
        scores = {
            method: wape(np.concatenate([f.forecasts[method] for f in mine]), actual) for method in METHODS
        }
        best_baseline = min((m for m in METHODS if m != ARIMA), key=scores.get)
        rows.append({
            "product_code": code,
            "folds": len(mine),
            "avg_daily_demand": float(actual.mean()),
            "arima_orders": sorted({f.arima_order for f in mine if f.arima_order}),
            "arima_wape": scores[ARIMA],
            "best_baseline": best_baseline,
            "best_baseline_wape": scores[best_baseline],
        })
    return rows
