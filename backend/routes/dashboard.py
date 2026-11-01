from fastapi import APIRouter

from db import DbConnection
from inventory import compute_inventory_policy

router = APIRouter(prefix="/api", tags=["dashboard"])

RECENT_TRANSACTION_LIMIT = 10


@router.get("/dashboard")
def get_dashboard(conn: DbConnection):
    total_products = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
    total_stock_value = conn.execute("SELECT SUM(current_stock * unit_cost) FROM products").fetchone()[0] or 0
    recent_transactions = conn.execute(
        """
        SELECT t.*, p.name AS product_name
        FROM transactions t
        JOIN products p ON t.product_id = p.id
        ORDER BY t.transaction_date DESC
        LIMIT ?
        """,
        (RECENT_TRANSACTION_LIMIT,),
    ).fetchall()

    products = [dict(row) for row in conn.execute("SELECT * FROM products").fetchall()]
    low_stock_products = []
    for product in products:
        policy = compute_inventory_policy(product, conn)
        has_demand = policy["avg_daily_demand"] > 0
        if has_demand and product["current_stock"] <= policy["reorder_point"]:
            low_stock_products.append({
                "id": product["id"],
                "name": product["name"],
                "code": product["code"],
                "current_stock": product["current_stock"],
                "unit": product["unit"],
                "rop": int(policy["reorder_point"]),
                "eoq": int(policy["eoq"]),
            })

    return {
        "total_products": total_products,
        "low_stock_count": len(low_stock_products),
        "low_stock_products": low_stock_products,
        "total_stock_value": total_stock_value,
        "recent_transactions": [dict(row) for row in recent_transactions],
    }
