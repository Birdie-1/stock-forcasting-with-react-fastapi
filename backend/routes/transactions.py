from typing import Optional

from fastapi import APIRouter, HTTPException

from db import DbConnection
from models import TransactionCreate
from shopday import shop_today
from routes.products import get_product_or_404

router = APIRouter(prefix="/api/transactions", tags=["transactions"])


@router.post("")
def create_transaction(transaction: TransactionCreate, conn: DbConnection):
    """Record a Stock-in or Stock-out. Every Stock-out is also recorded as a Sale dated today (Shop Day).

    A Sale dated today doesn't touch the cached Inventory Policy: its Demand series
    ends yesterday, and the new Shop Day refreshes it.
    """
    product = get_product_or_404(conn, transaction.product_id)
    on_hand = product["current_stock"]

    if transaction.transaction_type == "in":
        new_stock = on_hand + transaction.quantity
    elif transaction.transaction_type == "out":
        if on_hand < transaction.quantity:
            raise HTTPException(status_code=400, detail="Insufficient stock")
        new_stock = on_hand - transaction.quantity
    else:
        raise HTTPException(status_code=400, detail="Invalid transaction type")

    conn.execute(
        "INSERT INTO transactions (product_id, transaction_type, quantity, note) VALUES (?, ?, ?, ?)",
        (transaction.product_id, transaction.transaction_type, transaction.quantity, transaction.note),
    )
    if transaction.transaction_type == "out":
        conn.execute(
            "INSERT INTO sales_history (product_id, sale_date, quantity) VALUES (?, ?, ?)",
            (transaction.product_id, shop_today().isoformat(), transaction.quantity),
        )
    conn.execute("UPDATE products SET current_stock = ? WHERE id = ?", (new_stock, transaction.product_id))
    conn.commit()

    return {"message": "Transaction recorded successfully", "new_stock": new_stock}


@router.get("")
def list_transactions(conn: DbConnection, product_id: Optional[int] = None):
    query = """
        SELECT t.*, p.name AS product_name, p.code AS product_code
        FROM transactions t
        JOIN products p ON t.product_id = p.id
    """
    params: tuple = ()
    if product_id:
        query += " WHERE t.product_id = ?"
        params = (product_id,)
    query += " ORDER BY t.transaction_date DESC"

    return [dict(row) for row in conn.execute(query, params).fetchall()]
