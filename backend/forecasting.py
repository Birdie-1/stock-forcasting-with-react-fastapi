"""ARIMA demand forecasting over a daily Demand series."""
import itertools
import warnings
from dataclasses import dataclass
from datetime import date, timedelta

import numpy as np
import pandas as pd
from statsmodels.tsa.arima.model import ARIMA
from statsmodels.tsa.arima_process import arma2ma
from statsmodels.tsa.stattools import adfuller

MIN_SALES_FOR_FORECAST = 10
STATIONARITY_P_VALUE = 0.05
# A fit is only usable if its Forecast stays finite and below this multiple of the highest
# daily Demand ever seen, over this many days. Beyond that it is a numerically broken fit
# (seen on x86: a lowest-AIC model whose Forecast exploded and whose intervals were NaN).
MAX_FORECAST_MULTIPLE = 5
USABILITY_CHECK_DAYS = 365


def daily_demand(sales: list[dict], through: date) -> pd.Series:
    """Demand per Shop Day from the first Sale through `through`, oldest first.

    Shop Days without Sales count as zero Demand, including the days between the
    last Sale and `through`. Sales dated after `through` are left out.
    """
    if not sales:
        return pd.Series(dtype=float)
    df = pd.DataFrame(sales)
    df["sale_date"] = pd.to_datetime(df["sale_date"])
    df = df[df["sale_date"] <= pd.Timestamp(through)]
    if df.empty:
        return pd.Series(dtype=float)
    totals = df.groupby("sale_date")["quantity"].sum()
    days = pd.date_range(totals.index.min(), pd.Timestamp(through), freq="D")
    return totals.reindex(days, fill_value=0).astype(float)


@dataclass
class FittedModel:
    order: tuple[int, int, int]
    result: object  # statsmodels ARIMAResults

    @property
    def residual_std(self) -> float:
        """Standard deviation of the one-step forecast errors, i.e. the model's daily forecast error.

        The first `d` residuals are skipped: before the differencing has history
        to work with they are just the raw starting values.
        """
        residuals = np.asarray(self.result.resid)[self.order[1]:]
        return float(np.std(residuals, ddof=1)) if len(residuals) > 1 else 0.0

    def lead_time_std(self, lead_time_days: int) -> float:
        """Standard deviation of the error in total Demand over the lead time.

        The lead time is Forecast days 2 .. L+1 (today, day 1, is skipped). A day's
        Forecast error carries the shocks of the days before it, so with AR terms or
        differencing the daily errors are correlated and the total spreads wider than
        `residual_std * sqrt(L)`. Writing each day's error as a sum of the daily shocks
        (the model's MA(∞) weights psi), the shock on day k enters the total with weight
        c_k = sum of psi[h - k] over the lead-time days h >= k, so the variance is
        residual_std² * sum(c_k²). With no AR, MA or differencing this is exactly
        residual_std * sqrt(L).
        """
        if lead_time_days <= 0:
            return 0.0
        steps = lead_time_days + 1  # today plus the lead time
        ar = np.asarray(self.result.polynomial_ar, dtype=float)
        for _ in range(self.order[1]):
            ar = np.convolve(ar, [1.0, -1.0])  # (1 - B)^d: the differencing is part of the AR side
        psi = arma2ma(ar, np.asarray(self.result.polynomial_ma, dtype=float), lags=steps)
        cumulative = np.cumsum(psi)
        # Shock k (1-based) reaches lead-time days max(k, 2) .. steps: psi[max(k,2)-k .. steps-k].
        weights = [cumulative[steps - k] - (cumulative[0] if k == 1 else 0.0) for k in range(1, steps + 1)]
        return float(self.residual_std * np.sqrt(np.sum(np.square(weights))))

    def forecast(self, days: int) -> tuple[list[float], list[list[float]]]:
        """Forecast `days` Shop Days starting tomorrow, with 95% confidence intervals.

        The series ends yesterday, so step 1 is today and is skipped.
        Forecast Demand can't be negative; the interval bounds are left as fitted.
        """
        prediction = self.result.get_forecast(steps=days + 1)
        values = np.maximum(np.asarray(prediction.predicted_mean)[1:], 0)
        intervals = np.asarray(prediction.conf_int())[1:]
        return values.tolist(), intervals.tolist()


def forecast_dates(through: date, days: int) -> list[str]:
    """The Shop Days `FittedModel.forecast` covers when the series ends on `through` (yesterday):
    today is skipped, so the first date is `through` + 2 days, i.e. tomorrow."""
    return [(through + timedelta(days=i + 2)).isoformat() for i in range(days)]


def fit_best_arima(series: pd.Series, max_p=3, max_d=2, max_q=3,
                   preferred_orders: list[tuple[int, int, int]] | None = None) -> FittedModel | None:
    """Grid-search (p, d, q) and return the usable fit with the lowest AIC. None when there is none.

    The ADF test decides whether the series needs differencing: a stationary
    series only tries d=0, otherwise d ranges over 1..max_d.

    With `preferred_orders` only those orders are fitted, and the full grid
    search runs only if none of them gives a usable fit. The demo uses this to
    skip the grid search on a slow CPU when it already knows a good order.
    """
    values = np.asarray(series, dtype=float)
    if preferred_orders:
        model = _best_usable(values, preferred_orders)
        if model is not None:
            return model

    d_range = range(0, 1) if _is_stationary(values) else range(1, max_d + 1)
    orders = [
        order for order in itertools.product(range(max_p + 1), d_range, range(max_q + 1))
        if not (order[0] == 0 and order[2] == 0)
    ]
    return _best_usable(values, orders)


def _best_usable(values: np.ndarray, orders) -> FittedModel | None:
    """Fit each order and return the usable one with the lowest AIC."""
    candidates = []
    for order in orders:
        result = fit_arima(values, tuple(order))
        if result is not None:
            candidates.append(FittedModel(tuple(order), result))

    for model in sorted(candidates, key=lambda m: m.result.aic):
        if is_usable(model, values):
            return model
    return None


def is_usable(model: FittedModel, history: np.ndarray, days: int = USABILITY_CHECK_DAYS) -> bool:
    """True when the model's Forecast and intervals are finite and the Forecast stays plausible."""
    if not np.isfinite(model.residual_std):
        return False
    try:
        values, intervals = model.forecast(days)
    except Exception:
        return False
    if not (np.all(np.isfinite(values)) and np.all(np.isfinite(intervals))):
        return False
    ceiling = MAX_FORECAST_MULTIPLE * max(float(np.max(history)) if len(history) else 0.0, 1.0)
    return float(np.max(values)) <= ceiling


def fit_arima(series, order: tuple[int, int, int]):
    """Fit one ARIMA order. None if it fails or produces non-finite numbers."""
    try:
        # statsmodels warns loudly about convergence on short or noisy series.
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            result = ARIMA(np.asarray(series, dtype=float), order=order).fit()
    except Exception:
        return None
    if not np.isfinite(result.aic):
        return None
    return result


def _is_stationary(values: np.ndarray) -> bool:
    try:
        return adfuller(values)[1] < STATIONARITY_P_VALUE
    except Exception:  # e.g. a constant series
        return False
