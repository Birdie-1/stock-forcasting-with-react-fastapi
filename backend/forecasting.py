"""ARIMA demand forecasting."""
import itertools
import warnings

import numpy as np
import pandas as pd
from statsmodels.tsa.arima.model import ARIMA
from statsmodels.tsa.stattools import adfuller

MIN_SALES_FOR_FORECAST = 10
FALLBACK_ARIMA_ORDER = (1, 1, 1)
STATIONARITY_P_VALUE = 0.05


def to_daily_series(sales: list[dict]) -> pd.Series:
    """Total quantity per day from the first to the last Sale; days without Sales are 0."""
    df = pd.DataFrame(sales)
    df["sale_date"] = pd.to_datetime(df["sale_date"])
    return df.resample("D", on="sale_date")["quantity"].sum()


def find_best_arima_params(data, max_p=3, max_d=2, max_q=3) -> tuple[int, int, int]:
    """Grid-search (p, d, q) and return the order with the lowest AIC.

    The ADF test decides whether the series needs differencing: a stationary
    series only tries d=0, otherwise d ranges over 1..max_d.
    """
    is_stationary = adfuller(data)[1] < STATIONARITY_P_VALUE
    d_range = range(0, 1) if is_stationary else range(1, max_d + 1)

    best_aic = np.inf
    best_order = None
    for order in itertools.product(range(max_p + 1), d_range, range(max_q + 1)):
        p, _, q = order
        if p == 0 and q == 0:
            continue
        try:
            aic = _fit(data, order).aic
        except Exception:
            continue
        if aic < best_aic:
            best_aic, best_order = aic, order

    return best_order or FALLBACK_ARIMA_ORDER


def forecast_demand(sales: list[dict], periods: int = 30):
    """Forecast daily demand for the next `periods` days.

    Returns (values, confidence_intervals, arima_order), or (None, None, None)
    when there are too few Sales to fit a model.
    """
    if len(sales) < MIN_SALES_FOR_FORECAST:
        return None, None, None

    daily_sales = to_daily_series(sales)
    order = find_best_arima_params(daily_sales.values)
    fitted = _fit(daily_sales, order)

    values = np.maximum(fitted.forecast(steps=periods), 0)  # demand can't be negative
    confidence_intervals = fitted.get_forecast(steps=periods).conf_int()

    return values.tolist(), confidence_intervals.values.tolist(), order


def _fit(data, order):
    # statsmodels warns loudly about convergence on short or noisy series.
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return ARIMA(data, order=order).fit()
