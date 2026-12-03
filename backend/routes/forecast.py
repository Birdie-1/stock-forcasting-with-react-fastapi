from datetime import timedelta

import pandas as pd
from fastapi import APIRouter, HTTPException

from db import DbConnection
from forecasting import MIN_SALES_FOR_FORECAST, forecast_demand
from inventory import compute_inventory_policy
from routes.products import get_product_or_404

router = APIRouter(prefix="/api/forecast", tags=["forecast"])


@router.get("/{product_id}")
def get_forecast(product_id: int, conn: DbConnection, periods: int = 30):
    product = get_product_or_404(conn, product_id)
    sales = [
        dict(row)
        for row in conn.execute(
            "SELECT sale_date, quantity FROM sales_history WHERE product_id = ? ORDER BY sale_date",
            (product_id,),
        ).fetchall()
    ]
    if len(sales) < MIN_SALES_FOR_FORECAST:
        raise HTTPException(
            status_code=400,
            detail=f"Insufficient sales data for forecasting (minimum {MIN_SALES_FOR_FORECAST} records)",
        )

    values, confidence_intervals, arima_order = forecast_demand(sales, periods)
    if values is None:
        raise HTTPException(status_code=500, detail="Forecasting failed")
    p, d, q = arima_order

    policy = compute_inventory_policy(product, conn)
    last_sale_date = pd.to_datetime(sales[-1]["sale_date"])
    forecast_dates = [(last_sale_date + timedelta(days=i + 1)).strftime("%Y-%m-%d") for i in range(periods)]
    needs_reorder = product["current_stock"] <= policy["reorder_point"]

    return {
        "product": product,
        "forecast": {
            "dates": forecast_dates,
            "values": values,
            "confidence_intervals": confidence_intervals,
            "arima_params": {"p": p, "d": d, "q": q},
        },
        "metrics": {
            "avg_daily_demand": round(policy["avg_daily_demand"], 2),
            "demand_std": round(policy["demand_std"], 2),
            "annual_demand": round(policy["annual_demand"], 2),
            "eoq": policy["eoq"],
            "safety_stock": policy["safety_stock"],
            "reorder_point": policy["reorder_point"],
            "current_stock": product["current_stock"],
            "stock_status": "ต้องสั่งซื้อ" if needs_reorder else "ปกติ",
        },
    }
