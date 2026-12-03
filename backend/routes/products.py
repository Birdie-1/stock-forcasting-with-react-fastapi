import sqlite3
from typing import Optional

from fastapi import APIRouter, HTTPException

from db import DbConnection
from models import ProductCreate, ProductUpdate
from policies import POLICY_INPUTS, mark_policy_stale, products_with_status

router = APIRouter(prefix="/api/products", tags=["products"])


def get_product_or_404(conn: sqlite3.Connection, product_id: int) -> dict:
    row = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Product not found")
    return dict(row)


@router.post("")
def create_product(product: ProductCreate, conn: DbConnection):
    try:
        cursor = conn.execute(
            """
            INSERT INTO products (code, name, category, unit, unit_cost, ordering_cost,
                                  holding_cost_percentage, lead_time_days, current_stock)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (product.code, product.name, product.category, product.unit, product.unit_cost,
             product.ordering_cost, product.holding_cost_percentage, product.lead_time_days,
             product.current_stock),
        )
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=400, detail="Product code already exists")
    conn.commit()
    return {"id": cursor.lastrowid, "message": "Product created successfully"}


@router.get("")
def list_products(conn: DbConnection, search: Optional[str] = None):
    """Products with their stock_status (out_of_stock > reorder > healthy) and Reorder Point."""
    if search:
        pattern = f"%{search}%"
        return products_with_status(
            conn, "WHERE code LIKE ? OR name LIKE ? OR category LIKE ?", (pattern, pattern, pattern)
        )
    return products_with_status(conn)


@router.get("/{product_id}")
def get_product(product_id: int, conn: DbConnection):
    get_product_or_404(conn, product_id)
    return products_with_status(conn, "WHERE id = ?", (product_id,))[0]


@router.put("/{product_id}")
def update_product(product_id: int, product: ProductUpdate, conn: DbConnection):
    changes = product.model_dump(exclude_none=True)
    if not changes:
        raise HTTPException(status_code=400, detail="No fields to update")

    current = get_product_or_404(conn, product_id)
    # Column names come from the ProductUpdate model, never from user input.
    assignments = ", ".join(f"{column} = ?" for column in changes)
    conn.execute(f"UPDATE products SET {assignments} WHERE id = ?", [*changes.values(), product_id])
    # The edit form sends every field, so compare values rather than keys.
    if any(current[column] != changes[column] for column in POLICY_INPUTS & changes.keys()):
        mark_policy_stale(conn, product_id)
    conn.commit()
    return {"message": "Product updated successfully"}


@router.delete("/{product_id}")
def delete_product(product_id: int, conn: DbConnection):
    """Delete a Product that has never moved. Products with Sales or transactions are kept for the record."""
    get_product_or_404(conn, product_id)
    has_history = conn.execute(
        """
        SELECT EXISTS (SELECT 1 FROM sales_history WHERE product_id = ?)
            OR EXISTS (SELECT 1 FROM transactions WHERE product_id = ?)
        """,
        (product_id, product_id),
    ).fetchone()[0]
    if has_history:
        raise HTTPException(
            status_code=409,
            detail="Product has sales or transactions, so it cannot be deleted",
        )
    conn.execute("DELETE FROM products WHERE id = ?", (product_id,))
    conn.commit()
    return {"message": "Product deleted successfully"}
