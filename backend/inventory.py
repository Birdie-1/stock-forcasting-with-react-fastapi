"""Inventory math: EOQ, Safety Stock, Reorder Point, and the Inventory Policy built from them.

The Forecast drives the policy (ADR 0001): lead-time Demand is the sum of the
Forecast over the lead time, Safety Stock covers the model's error in that sum
(ADR 0004), and EOQ's annual Demand is the mean daily Forecast over the Planning Horizon.
Without a Forecast the policy falls back to plain averages of past Sales.
"""
import math
from dataclasses import asdict, dataclass, field
from datetime import date

import numpy as np
from scipy import stats

from forecasting import MIN_SALES_FOR_FORECAST, daily_demand, fit_best_arima

DAYS_PER_YEAR = 365
DEFAULT_SERVICE_LEVEL = 0.95
MIN_PLANNING_HORIZON_DAYS = 30
MIN_SALES_FOR_POLICY = 2
FORECAST_CACHE_DAYS = 365  # the longest Forecast /api/forecast serves; kept with the policy

BASIS_FORECAST = "forecast"
BASIS_HISTORY = "history"


def calculate_eoq(annual_demand, ordering_cost, holding_cost) -> float:
    """Economic Order Quantity: sqrt(2 * D * S / H)."""
    if annual_demand <= 0 or holding_cost <= 0:
        return 0.0
    return float(np.sqrt((2 * annual_demand * ordering_cost) / holding_cost))


def calculate_safety_stock(lead_time_std, service_level=DEFAULT_SERVICE_LEVEL) -> float:
    """Safety Stock: z * the standard deviation of total Demand over the lead time."""
    return float(stats.norm.ppf(service_level) * lead_time_std)


def independent_days_std(daily_std, lead_time_days) -> float:
    """Spread of total Demand over the lead time when each day varies independently: sigma * sqrt(L)."""
    return float(daily_std * np.sqrt(max(lead_time_days, 0)))


def calculate_rop(lead_time_demand, safety_stock) -> float:
    """Reorder Point: Demand expected during the lead time + Safety Stock."""
    return float(lead_time_demand + safety_stock)


def whole_units(quantity: float) -> int:
    """Round a quantity up to a whole unit. Float noise (70.0000001) doesn't count as a fraction."""
    return math.ceil(round(quantity, 6))


def planning_horizon(lead_time_days: int) -> int:
    """Upcoming Shop Days whose Forecast feeds the policy: the lead time or 30 days, whichever is longer."""
    return max(lead_time_days, MIN_PLANNING_HORIZON_DAYS)


@dataclass
class InventoryPolicy:
    """A Product's Reorder Point, Safety Stock and EOQ with the Policy Basis they came from.

    basis is None (and the three quantities are None) when there are fewer than
    two Sales: then there is no Reorder Point at all.
    """
    basis: str | None
    demand_through: str          # last Shop Day of the Demand series (ISO date)
    last_sale_date: str | None
    planning_horizon_days: int
    avg_daily_demand: float      # mean daily Forecast over the horizon, or mean past Demand
    demand_std: float            # daily forecast error, or std of past Demand
    annual_demand: float
    lead_time_demand: float
    reorder_point: int | None
    safety_stock: int | None
    eoq: int | None
    arima_order: tuple[int, int, int] | None = None
    # The fitted model's Forecast from tomorrow, (values, 95% intervals), FORECAST_CACHE_DAYS long.
    # Kept so the Forecast chart never refits; not part of the policy itself.
    forecast: tuple[list[float], list[list[float]]] | None = field(default=None, repr=False, compare=False)

    def to_api(self) -> dict:
        body = asdict(self)
        body.pop("forecast")
        order = body.pop("arima_order")
        body["arima_params"] = dict(zip("pdq", order)) if order else None
        return body


def compute_inventory_policy(product: dict, sales: list[dict], through: date,
                             preferred_orders: list[tuple[int, int, int]] | None = None) -> InventoryPolicy:
    """Build a Product's Inventory Policy from its Sales up to and including `through`.

    `preferred_orders` is passed to `fit_best_arima`: try these ARIMA orders before a grid search.
    """
    lead_time = product["lead_time_days"] or 0
    horizon = planning_horizon(lead_time)
    series = daily_demand(sales, through)
    sales_used = [s for s in sales if str(s["sale_date"]) <= through.isoformat()]

    common = {
        "demand_through": through.isoformat(),
        "last_sale_date": max((str(s["sale_date"]) for s in sales_used), default=None),
        "planning_horizon_days": horizon,
    }
    holding_cost = product["unit_cost"] * product["holding_cost_percentage"]

    def build(basis, daily_mean, daily_std, lead_time_demand, lead_time_std, order=None, forecast=None):
        annual_demand = daily_mean * DAYS_PER_YEAR
        safety_stock = calculate_safety_stock(lead_time_std)
        return InventoryPolicy(
            basis=basis,
            avg_daily_demand=daily_mean,
            demand_std=daily_std,
            annual_demand=annual_demand,
            lead_time_demand=lead_time_demand,
            safety_stock=whole_units(safety_stock),
            reorder_point=whole_units(calculate_rop(lead_time_demand, safety_stock)),
            eoq=whole_units(calculate_eoq(annual_demand, product["ordering_cost"], holding_cost)),
            arima_order=order,
            forecast=forecast,
            **common,
        )

    if len(sales_used) >= MIN_SALES_FOR_FORECAST:
        model = fit_best_arima(series, preferred_orders=preferred_orders)
        if model is not None:
            values, intervals = model.forecast(max(horizon, FORECAST_CACHE_DAYS))
            planned = values[:horizon]
            return build(BASIS_FORECAST, float(np.mean(planned)), model.residual_std,
                         float(np.sum(planned[:lead_time])), model.lead_time_std(lead_time),
                         model.order, (values, intervals))

    if len(sales_used) >= MIN_SALES_FOR_POLICY:
        daily_mean = float(series.mean())
        daily_std = float(series.std()) if len(series) > 1 else 0.0
        return build(BASIS_HISTORY, daily_mean, daily_std, daily_mean * lead_time,
                     independent_days_std(daily_std, lead_time))

    daily_mean = float(series.mean()) if len(series) else 0.0
    return InventoryPolicy(
        basis=None, avg_daily_demand=daily_mean, demand_std=0.0,
        annual_demand=daily_mean * DAYS_PER_YEAR, lead_time_demand=daily_mean * lead_time,
        reorder_point=None, safety_stock=None, eoq=None, **common,
    )
