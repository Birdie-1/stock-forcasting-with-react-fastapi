from fastapi import APIRouter

from db import DbConnection
from inventory import compute_inventory_policy

router = APIRouter(prefix="/api", tags=["analytics"])

SALES_TREND_DAYS = 30
TOP_PRODUCT_LIMIT = 10


@router.get("/analytics")
def get_analytics(conn: DbConnection):
    sales_trends = conn.execute(
        """
        SELECT sale_date, SUM(quantity) AS total_qty
        FROM sales_history
        WHERE sale_date >= date('now', ?)
        GROUP BY sale_date
        ORDER BY sale_date
        """,
        (f"-{SALES_TREND_DAYS} days",),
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
        "turn_rate": _turn_rate(conn),
        "stock_health": _stock_health(conn),
    }


def _turn_rate(conn) -> float:
    """All-time sales value divided by current stock value."""
    sales_value = conn.execute(
        "SELECT SUM(s.quantity * p.unit_cost) FROM sales_history s JOIN products p ON s.product_id = p.id"
    ).fetchone()[0]
    stock_value = conn.execute("SELECT SUM(current_stock * unit_cost) FROM products").fetchone()[0]
    if not stock_value or stock_value <= 0:
        return 0
    return round(sales_value / stock_value, 2)


def _stock_health(conn) -> dict:
    counts = {"healthy": 0, "low_stock": 0, "out_of_stock": 0}
    for row in conn.execute("SELECT * FROM products").fetchall():
        product = dict(row)
        if product["current_stock"] <= 0:
            counts["out_of_stock"] += 1
            continue
        policy = compute_inventory_policy(product, conn)
        if policy["avg_daily_demand"] > 0 and product["current_stock"] <= policy["reorder_point"]:
            counts["low_stock"] += 1
        else:  # includes Products with no Sales
            counts["healthy"] += 1
    return counts
