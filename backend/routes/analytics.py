from datetime import timedelta

from fastapi import APIRouter

from db import DbConnection
from policies import count_by_status, products_with_status
from shopday import shop_today

router = APIRouter(prefix="/api", tags=["analytics"])

SALES_TREND_DAYS = 30
TOP_PRODUCT_LIMIT = 10
TURNOVER_DAYS = 365


@router.get("/analytics")
def get_analytics(conn: DbConnection):
    sales_trends = conn.execute(
        """
        SELECT sale_date, SUM(quantity) AS total_qty
        FROM sales_history
        WHERE sale_date >= ?
        GROUP BY sale_date
        ORDER BY sale_date
        """,
        (_first_of_last(SALES_TREND_DAYS),),
    ).fetchall()

    top_products = conn.execute(
        """
        SELECT p.name, SUM(s.quantity) AS total_qty
        FROM sales_history s
        JOIN products p ON s.product_id = p.id
        GROUP BY p.id
        ORDER BY total_qty DESC
        LIMIT ?
        """,
        (TOP_PRODUCT_LIMIT,),
    ).fetchall()

    category_value = conn.execute(
        """
        SELECT category, SUM(current_stock * unit_cost) AS value
        FROM products
        GROUP BY category
        ORDER BY value DESC
        """
    ).fetchall()

    return {
        "sales_trends": [dict(row) for row in sales_trends],
        "top_products": [dict(row) for row in top_products],
        "category_value": [dict(row) for row in category_value],
        "inventory_turnover": _inventory_turnover(conn),
        "stock_status_counts": count_by_status(products_with_status(conn)),
    }


def _first_of_last(days: int) -> str:
    """The first Shop Day of the last `days` Shop Days, today included."""
    return (shop_today() - timedelta(days=days - 1)).isoformat()


def _inventory_turnover(conn) -> float:
    """Cost of Sales over the last 365 Shop Days divided by the current value of On-hand Stock."""
    sales_value = conn.execute(
        """
        SELECT SUM(s.quantity * p.unit_cost)
        FROM sales_history s
        JOIN products p ON s.product_id = p.id
        WHERE s.sale_date >= ?
        """,
        (_first_of_last(TURNOVER_DAYS),),
    ).fetchone()[0] or 0
    stock_value = conn.execute("SELECT SUM(current_stock * unit_cost) FROM products").fetchone()[0]
    if not stock_value or stock_value <= 0:
        return 0
    return round(sales_value / stock_value, 2)
