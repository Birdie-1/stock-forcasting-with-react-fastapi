from fastapi import APIRouter

from db import DbConnection
from policies import OUT_OF_STOCK, REORDER, count_by_status, products_with_status

router = APIRouter(prefix="/api", tags=["dashboard"])

RECENT_TRANSACTION_LIMIT = 10
REORDER_LIST_FIELDS = ("id", "name", "code", "current_stock", "unit", "stock_status", "reorder_point", "eoq")


@router.get("/dashboard")
def get_dashboard(conn: DbConnection):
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

    products = products_with_status(conn)
    # Out of Stock first, then Reorder; within each, the lowest On-hand Stock first.
    needs_order = sorted(
        (p for p in products if p["stock_status"] in (OUT_OF_STOCK, REORDER)),
        key=lambda p: (p["stock_status"] != OUT_OF_STOCK, p["current_stock"]),
    )

    return {
        "total_products": len(products),
        "stock_status_counts": count_by_status(products),
        "reorder_products": [{field: p[field] for field in REORDER_LIST_FIELDS} for p in needs_order],
        "total_stock_value": total_stock_value,
        "recent_transactions": [dict(row) for row in recent_transactions],
    }
