from datetime import date

from fastapi import APIRouter, Query

from db import DbConnection
from forecasting import FittedModel, daily_demand, fit_arima, forecast_dates, is_usable
from policies import cached_forecast, get_inventory_policy, stock_status
from routes.products import get_product_or_404

router = APIRouter(prefix="/api/forecast", tags=["forecast"])


@router.get("/{product_id}")
def get_forecast(product_id: int, conn: DbConnection, periods: int = Query(30, ge=1, le=365)):
    """A Product's Inventory Policy, Stock Status, and a `periods`-day Forecast starting tomorrow.

    The policy always uses its own Planning Horizon, whatever `periods` is. When no
    Forecast is possible (fewer than 10 Sales, or no ARIMA fit) `forecast` is null and
    the policy says which basis it fell back to.
    """
    product = get_product_or_404(conn, product_id)
    policy = get_inventory_policy(conn, product)

    return {
        "product": product,
        "stock_status": stock_status(product["current_stock"], policy.reorder_point),
        "inventory_policy": policy.to_api(),
        "forecast": _forecast(conn, product_id, policy.arima_order, policy.demand_through, periods),
    }


def _forecast(conn, product_id: int, order, demand_through: str, periods: int) -> dict | None:
    """The Forecast stored with the policy, or (if missing) a refit of the cached ARIMA order."""
    if order is None:
        return None
    p, d, q = order
    through = date.fromisoformat(demand_through)
    cached = cached_forecast(conn, product_id, demand_through, periods)
    if cached is not None:
        values, confidence_intervals = cached
        return {
            "dates": forecast_dates(through, periods),
            "values": values,
            "confidence_intervals": confidence_intervals,
            "arima_params": {"p": p, "d": d, "q": q},
        }

    sales = [
        dict(row) for row in conn.execute(
            "SELECT sale_date, quantity FROM sales_history WHERE product_id = ?", (product_id,)
        )
    ]
    series = daily_demand(sales, through)
    result = fit_arima(series, order)
    if result is None or not is_usable(FittedModel(order, result), series.to_numpy()):
        return None
    values, confidence_intervals = FittedModel(order, result).forecast(periods)
    return {
        "dates": forecast_dates(through, periods),
        "values": values,
        "confidence_intervals": confidence_intervals,
        "arima_params": {"p": p, "d": d, "q": q},
    }
