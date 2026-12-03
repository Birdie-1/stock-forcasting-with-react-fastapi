"""Cached Inventory Policies (ADR 0002) and the Stock Status built on them.

An ARIMA grid search takes ~4 s per Product, so each Product's policy is stored
in the inventory_policies table and reused until it goes stale:
- its Sales up to the end of the Demand series change (see mark_policy_stale),
- its cost or lead-time inputs change, or
- a new Shop Day starts (the series always runs to yesterday).
A stale policy is recomputed on the next read. warm_up() fills the cache at startup.
"""
import json
import logging
import sqlite3
import threading
import time
from dataclasses import fields

import db
from inventory import InventoryPolicy, compute_inventory_policy
from shopday import last_complete_shop_day

log = logging.getLogger(__name__)

OUT_OF_STOCK = "out_of_stock"
REORDER = "reorder"
HEALTHY = "healthy"
STOCK_STATUSES = (OUT_OF_STOCK, REORDER, HEALTHY)  # in precedence order

# Product columns that feed the policy; changing any of them makes it stale.
POLICY_INPUTS = {"unit_cost", "ordering_cost", "holding_cost_percentage", "lead_time_days"}

# One computation at a time per process, so a request and the warm-up never fit
# the same Product twice. Cache hits don't take the lock.
_compute_lock = threading.Lock()

POLICY_FIELDS = [f.name for f in fields(InventoryPolicy) if f.name not in ("arima_order", "forecast")]


def stock_status(on_hand: int, reorder_point: int | None) -> str:
    """Out of Stock > Reorder > Healthy. Without a Reorder Point a Product is never Reorder."""
    if on_hand <= 0:
        return OUT_OF_STOCK
    if reorder_point is not None and on_hand <= reorder_point:
        return REORDER
    return HEALTHY


def get_inventory_policy(conn: sqlite3.Connection, product: dict) -> InventoryPolicy:
    """The Product's Inventory Policy, from the cache when it is fresh. Commits when it recomputes."""
    through = last_complete_shop_day().isoformat()
    cached = _read_fresh(conn, product["id"], through)
    if cached is not None:
        return cached

    with _compute_lock:
        cached = _read_fresh(conn, product["id"], through)  # another thread may have just computed it
        if cached is not None:
            return cached
        sales = [
            dict(row) for row in conn.execute(
                "SELECT sale_date, quantity FROM sales_history WHERE product_id = ? ORDER BY sale_date",
                (product["id"],),
            )
        ]
        policy = compute_inventory_policy(product, sales, last_complete_shop_day())
        save_policy(conn, product["id"], policy)
        conn.commit()
        return policy


def products_with_status(conn: sqlite3.Connection, where: str = "", params: tuple = ()) -> list[dict]:
    """Every Product (optionally filtered) with its stock_status and policy quantities."""
    rows = conn.execute(f"SELECT * FROM products {where} ORDER BY id", params).fetchall()
    result = []
    for row in rows:
        product = dict(row)
        policy = get_inventory_policy(conn, product)
        product["reorder_point"] = policy.reorder_point
        product["eoq"] = policy.eoq
        product["policy_basis"] = policy.basis
        product["stock_status"] = stock_status(product["current_stock"], policy.reorder_point)
        result.append(product)
    return result


def count_by_status(products: list[dict]) -> dict:
    counts = dict.fromkeys(STOCK_STATUSES, 0)
    for product in products:
        counts[product["stock_status"]] += 1
    return counts


def mark_policy_stale(conn: sqlite3.Connection, product_id: int, sale_date: str | None = None) -> None:
    """Flag a Product's cached policy for recomputation. Does not commit.

    With a sale_date, only flags it when that Sale falls inside the Demand series
    the policy was computed from; a Sale dated today is picked up when the day rolls over.
    """
    if sale_date is None:
        conn.execute("UPDATE inventory_policies SET stale = 1 WHERE product_id = ?", (product_id,))
    else:
        conn.execute(
            "UPDATE inventory_policies SET stale = 1 WHERE product_id = ? AND demand_through >= ?",
            (product_id, str(sale_date)),
        )


def warm_up(stop: threading.Event | None = None) -> int:
    """Compute every Product's policy that isn't fresh. Returns how many Products were checked."""
    started = time.monotonic()
    checked = 0
    with db.connection() as conn:
        for row in conn.execute("SELECT * FROM products ORDER BY id").fetchall():
            if stop is not None and stop.is_set():
                break
            get_inventory_policy(conn, dict(row))
            checked += 1
    log.info("Inventory Policy warm-up: %d products in %.1f s", checked, time.monotonic() - started)
    return checked


def start_warm_up() -> tuple[threading.Thread, threading.Event]:
    """Run warm_up() in a background thread so the API answers while it works."""
    stop = threading.Event()

    def run():
        try:
            warm_up(stop)
        except Exception:
            log.exception("Inventory Policy warm-up failed")

    thread = threading.Thread(target=run, name="policy-warm-up", daemon=True)
    thread.start()
    return thread, stop


def _read_fresh(conn, product_id: int, through: str) -> InventoryPolicy | None:
    row = conn.execute(
        "SELECT * FROM inventory_policies WHERE product_id = ? AND stale = 0 AND demand_through = ?",
        (product_id, through),
    ).fetchone()
    if row is None:
        return None
    row = dict(row)
    order = (row["arima_p"], row["arima_d"], row["arima_q"])
    return InventoryPolicy(
        **{name: row[name] for name in POLICY_FIELDS},
        arima_order=order if None not in order else None,
    )


def save_policy(conn, product_id: int, policy: InventoryPolicy) -> None:
    """Store a fresh policy for a Product, replacing any cached one. Does not commit."""
    p, d, q = policy.arima_order or (None, None, None)
    values = {name: getattr(policy, name) for name in POLICY_FIELDS}
    values.update(product_id=product_id, arima_p=p, arima_d=d, arima_q=q, stale=0)
    columns = ", ".join(values)
    placeholders = ", ".join("?" for _ in values)
    conn.execute(
        f"INSERT OR REPLACE INTO inventory_policies ({columns}, computed_at) "
        f"VALUES ({placeholders}, CURRENT_TIMESTAMP)",
        list(values.values()),
    )
    conn.execute("DELETE FROM policy_forecasts WHERE product_id = ?", (product_id,))
    if policy.forecast is not None:
        values, intervals = policy.forecast
        conn.execute(
            "INSERT INTO policy_forecasts (product_id, demand_through, forecast_values, forecast_intervals) "
            "VALUES (?, ?, ?, ?)",
            (product_id, policy.demand_through, json.dumps(values), json.dumps(intervals)),
        )


def cached_forecast(conn, product_id: int, demand_through: str, days: int):
    """The first `days` of the Forecast stored with the policy, as (values, intervals), or None."""
    row = conn.execute(
        "SELECT forecast_values, forecast_intervals FROM policy_forecasts WHERE product_id = ? AND demand_through = ?",
        (product_id, demand_through),
    ).fetchone()
    if row is None:
        return None
    values = json.loads(row["forecast_values"])
    if len(values) < days:
        return None
    return values[:days], json.loads(row["forecast_intervals"])[:days]
