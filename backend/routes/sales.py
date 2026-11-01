import io
import sqlite3

import pandas as pd
from fastapi import APIRouter, File, HTTPException, UploadFile

from db import DbConnection
from models import SaleCreate

router = APIRouter(prefix="/api/sales", tags=["sales"])

CSV_COLUMNS = ["product_code", "date", "quantity"]
CSV_IMPORT_NOTE = "Auto-imported from CSV"


@router.post("/bulk")
def create_bulk_sales(sales: list[SaleCreate], conn: DbConnection):
    """Record Sales without touching stock."""
    conn.executemany(
        "INSERT INTO sales_history (product_id, sale_date, quantity) VALUES (?, ?, ?)",
        [(sale.product_id, sale.sale_date, sale.quantity) for sale in sales],
    )
    conn.commit()
    return {"message": f"{len(sales)} sales records created successfully"}


@router.post("/upload")
def upload_sales_csv(conn: DbConnection, file: UploadFile = File(...)):
    """Import Sales from a CSV with columns product_code, date, quantity.

    Each row becomes a Sale plus a Stock-out, and is deducted from On-hand Stock.
    Rows with an unknown product code are skipped.
    """
    try:
        df = pd.read_csv(io.BytesIO(file.file.read()))
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

    if not all(column in df.columns for column in CSV_COLUMNS):
        raise HTTPException(status_code=400, detail=f"CSV must contain columns: {CSV_COLUMNS}")

    try:
        imported = 0
        for _, row in df.iterrows():
            product = conn.execute("SELECT id FROM products WHERE code = ?", (row["product_code"],)).fetchone()
            if product is None:
                continue
            _record_imported_sale(conn, product["id"], row["date"], int(row["quantity"]))
            imported += 1
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

    conn.commit()
    return {"message": f"Uploaded {imported} sales records successfully"}


@router.get("/{product_id}")
def get_sales_history(product_id: int, conn: DbConnection):
    rows = conn.execute(
        "SELECT * FROM sales_history WHERE product_id = ? ORDER BY sale_date",
        (product_id,),
    ).fetchall()
    return [dict(row) for row in rows]


def _record_imported_sale(conn: sqlite3.Connection, product_id: int, sale_date: str, quantity: int) -> None:
    conn.execute(
        "INSERT INTO sales_history (product_id, sale_date, quantity) VALUES (?, ?, ?)",
        (product_id, sale_date, quantity),
    )
    conn.execute(
        "INSERT INTO transactions (product_id, transaction_type, quantity, note) VALUES (?, 'out', ?, ?)",
        (product_id, quantity, CSV_IMPORT_NOTE),
    )
    conn.execute(
        "UPDATE products SET current_stock = current_stock - ? WHERE id = ?",
        (quantity, product_id),
    )
