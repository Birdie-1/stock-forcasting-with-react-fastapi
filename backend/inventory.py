"""Inventory math: EOQ, Safety Stock, Reorder Point, and the demand figures behind them."""
import sqlite3

import numpy as np
from scipy import stats

from forecasting import to_daily_series

DAYS_PER_YEAR = 365
DEFAULT_SERVICE_LEVEL = 0.95


def calculate_eoq(annual_demand, ordering_cost, holding_cost):
    """Economic Order Quantity: sqrt(2 * D * S / H)."""
    if annual_demand <= 0 or holding_cost <= 0:
        return 0
    return round(np.sqrt((2 * annual_demand * ordering_cost) / holding_cost), 2)


def calculate_safety_stock(demand_std, lead_time_days, service_level=DEFAULT_SERVICE_LEVEL):
    """Safety Stock: z * sigma * sqrt(lead time)."""
    z_score = stats.norm.ppf(service_level)
    return round(z_score * demand_std * np.sqrt(lead_time_days), 2)


def calculate_rop(avg_daily_demand, lead_time_days, safety_stock):
    """Reorder Point: lead-time demand + Safety Stock."""
    return round(avg_daily_demand * lead_time_days + safety_stock, 2)


def get_product_demand_metrics(product_id: int, conn: sqlite3.Connection) -> tuple[float, float]:
    """Mean and standard deviation of a Product's daily Sales. (0, 0) with fewer than 2 Sales."""
    rows = conn.execute(
        "SELECT sale_date, quantity FROM sales_history WHERE product_id = ? ORDER BY sale_date",
        (product_id,),
    ).fetchall()
    if len(rows) < 2:
        return 0.0, 0.0

    daily_sales = to_daily_series([dict(row) for row in rows])
    return float(daily_sales.mean()), float(daily_sales.std() or 0.0)


def compute_inventory_policy(product: dict, conn: sqlite3.Connection) -> dict:
    """Demand figures, Safety Stock, Reorder Point and EOQ for one Product."""
    avg_daily_demand, demand_std = get_product_demand_metrics(product["id"], conn)
    annual_demand = avg_daily_demand * DAYS_PER_YEAR
    holding_cost = product["unit_cost"] * product["holding_cost_percentage"]
    safety_stock = calculate_safety_stock(demand_std, product["lead_time_days"])

    return {
        "avg_daily_demand": avg_daily_demand,
        "demand_std": demand_std,
        "annual_demand": annual_demand,
        "safety_stock": safety_stock,
        "reorder_point": calculate_rop(avg_daily_demand, product["lead_time_days"], safety_stock),
        "eoq": calculate_eoq(annual_demand, product["ordering_cost"], holding_cost),
    }
