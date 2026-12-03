import io
import sqlite3
from collections import defaultdict
from datetime import datetime, timezone
from enum import Enum

import pandas as pd
from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from db import DbConnection
from models import SaleCreate
from policies import mark_policy_stale
from shopday import shop_today, utc_timestamp_for

router = APIRouter(prefix="/api/sales", tags=["sales"])

CSV_COLUMNS = ["product_code", "date", "quantity"]
CSV_IMPORT_NOTE = "Auto-imported from CSV"
MAX_ERRORS_SHOWN = 10


class UploadMode(str, Enum):
    BACKFILL = "backfill"  # Sales Backfill: Sales only; On-hand Stock already reflects them
    RECORD = "record"      # Record sales: each row is a Sale plus a Stock-out that lowers On-hand Stock


@router.post("/bulk")
def create_bulk_sales(sales: list[SaleCreate], conn: DbConnection):
    """Sales Backfill from JSON: record Sales without touching stock."""
    try:
        conn.executemany(
            "INSERT INTO sales_history (product_id, sale_date, quantity) VALUES (?, ?, ?)",
            [(sale.product_id, sale.sale_date, sale.quantity) for sale in sales],
        )
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=400, detail="Unknown product_id")
    for sale in sales:
        mark_policy_stale(conn, sale.product_id, sale.sale_date)
    conn.commit()
    return {"message": f"{len(sales)} sales records created successfully"}


@router.post("/upload")
def upload_sales_csv(conn: DbConnection, file: UploadFile = File(...), mode: UploadMode = Form(...)):
    """Import Sales from a CSV with columns product_code, date (YYYY-MM-DD), quantity.

    mode=backfill records Sales only. mode=record also writes a Stock-out per row on
    the Sale's Shop Day and lowers On-hand Stock, which may not go below zero.
    All or nothing: if any row is invalid, nothing is imported and every problem is listed.
    """
    try:
        df = pd.read_csv(io.BytesIO(file.file.read()), dtype=str, keep_default_na=False)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Could not read CSV: {e}")

    if not all(column in df.columns for column in CSV_COLUMNS):
        raise HTTPException(status_code=400, detail=f"CSV must contain columns: {CSV_COLUMNS}")
    if df.empty:
        raise HTTPException(status_code=400, detail="CSV has no rows")

    rows, errors = _validate_rows(conn, df)
    if mode == UploadMode.RECORD:
        errors += _stock_errors(conn, rows)
    if errors:
        shown = "; ".join(errors[:MAX_ERRORS_SHOWN])
        more = f" (and {len(errors) - MAX_ERRORS_SHOWN} more)" if len(errors) > MAX_ERRORS_SHOWN else ""
        raise HTTPException(
            status_code=400,
            detail=f"Nothing was imported. {len(errors)} problem(s): {shown}{more}",
        )

    for row in rows:
        _insert_sale(conn, row, record_stock_out=mode == UploadMode.RECORD)
    conn.commit()
    return {
        "message": f"Imported {len(rows)} sales records ({mode.value})",
        "imported": len(rows),
        "mode": mode.value,
    }


@router.get("/{product_id}")
def get_sales_history(product_id: int, conn: DbConnection):
    rows = conn.execute(
        "SELECT * FROM sales_history WHERE product_id = ? ORDER BY sale_date",
        (product_id,),
    ).fetchall()
    return [dict(row) for row in rows]


def _validate_rows(conn: sqlite3.Connection, df: pd.DataFrame) -> tuple[list[dict], list[str]]:
    """Parse every row. Returns the parsed rows and a message per problem (line numbers as in the file)."""
    product_ids = {row["code"]: row["id"] for row in conn.execute("SELECT id, code FROM products")}
    today = shop_today()
    rows, errors = [], []

    for index, raw in df.iterrows():
        line = index + 2  # line 1 is the header
        code = raw["product_code"].strip()
        problems = []

        if code not in product_ids:
            problems.append(f"unknown product code '{code}'")
        try:
            sale_date = datetime.strptime(raw["date"].strip(), "%Y-%m-%d").date()
            if sale_date > today:
                problems.append(f"date {sale_date} is in the future")
        except ValueError:
            sale_date = None
            problems.append(f"date '{raw['date']}' is not YYYY-MM-DD")
        try:
            quantity = int(raw["quantity"].strip())
            if quantity <= 0:
                problems.append("quantity must be at least 1")
        except ValueError:
            quantity = None
            problems.append(f"quantity '{raw['quantity']}' is not a whole number")

        if problems:
            errors.append(f"line {line}: {', '.join(problems)}")
        else:
            rows.append({"product_id": product_ids[code], "code": code,
                         "sale_date": sale_date, "quantity": quantity})
    return rows, errors


def _stock_errors(conn: sqlite3.Connection, rows: list[dict]) -> list[str]:
    """Record mode can't take any Product's On-hand Stock below zero."""
    needed = defaultdict(int)
    for row in rows:
        needed[(row["product_id"], row["code"])] += row["quantity"]
    errors = []
    for (product_id, code), quantity in needed.items():
        on_hand = conn.execute("SELECT current_stock FROM products WHERE id = ?", (product_id,)).fetchone()[0]
        if quantity > on_hand:
            errors.append(f"{code}: needs {quantity} but only {on_hand} on hand")
    return errors


def _insert_sale(conn: sqlite3.Connection, row: dict, record_stock_out: bool) -> None:
    sale_date = row["sale_date"]
    conn.execute(
        "INSERT INTO sales_history (product_id, sale_date, quantity) VALUES (?, ?, ?)",
        (row["product_id"], sale_date.isoformat(), row["quantity"]),
    )
    mark_policy_stale(conn, row["product_id"], sale_date.isoformat())
    if not record_stock_out:
        return

    # The Stock-out lands on the Sale's Shop Day: now if that is today, else midday that day.
    if sale_date == shop_today():
        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    else:
        timestamp = utc_timestamp_for(sale_date)
    conn.execute(
        """
        INSERT INTO transactions (product_id, transaction_type, quantity, transaction_date, note)
        VALUES (?, 'out', ?, ?, ?)
        """,
        (row["product_id"], row["quantity"], timestamp, CSV_IMPORT_NOTE),
    )
    conn.execute(
        "UPDATE products SET current_stock = current_stock - ? WHERE id = ?",
        (row["quantity"], row["product_id"]),
    )
