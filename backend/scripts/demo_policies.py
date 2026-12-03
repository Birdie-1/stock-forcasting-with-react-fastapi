"""Precomputed Inventory Policies for the demo seed, so a cold start doesn't run 15 ARIMA grid searches.

The demo seed is deterministic: every run inserts the same Products and the same
daily quantities, only shifted so the last Sale is yesterday. A policy depends
on those quantities and the Product's inputs, never on the calendar dates, so it
can be computed once when the Docker image is built and reused by every
container that seeds itself.

Each saved policy carries a fingerprint of its inputs (cost/lead-time fields
and the daily Demand series). On load, a policy is only used when the
fingerprint still matches the database; anything else is left for the normal
warm-up to compute, so a stale file can never produce wrong numbers.

Build the file (the Dockerfile does this):  python -m scripts.demo_policies [path]
"""
import hashlib
import json
import os
import sqlite3
import sys
import tempfile
import time
from datetime import date, timedelta
from pathlib import Path

import db
from forecasting import daily_demand
from inventory import FORECAST_CACHE_DAYS, InventoryPolicy
from policies import POLICY_FIELDS, cached_forecast, get_inventory_policy, save_policy
from shopday import last_complete_shop_day

DEFAULT_PATH = Path(__file__).resolve().parent.parent / "demo_policies.json"
POLICY_INPUTS = ("unit_cost", "ordering_cost", "holding_cost_percentage", "lead_time_days")


def policies_path() -> Path:
    """Where the precomputed policies live; override with DEMO_POLICIES."""
    return Path(os.environ.get("DEMO_POLICIES", DEFAULT_PATH))


def fingerprint(conn: sqlite3.Connection, product: dict, through: date) -> str:
    """Hash of everything a Product's policy is computed from, independent of calendar dates."""
    sales = [
        dict(row) for row in conn.execute(
            "SELECT sale_date, quantity FROM sales_history WHERE product_id = ?", (product["id"],)
        )
    ]
    inputs = {
        "product": [product[column] for column in POLICY_INPUTS],
        "sales_rows": sum(1 for s in sales if s["sale_date"] <= through.isoformat()),
        "demand": daily_demand(sales, through).tolist(),
    }
    return hashlib.sha256(json.dumps(inputs).encode()).hexdigest()


def export_policies(conn: sqlite3.Connection) -> dict:
    """Every Product's current policy (computed now if needed), keyed by product code."""
    exported = {}
    for row in conn.execute("SELECT * FROM products ORDER BY id").fetchall():
        product = dict(row)
        policy = get_inventory_policy(conn, product)
        through = date.fromisoformat(policy.demand_through)
        values = {name: getattr(policy, name) for name in POLICY_FIELDS}
        last_sale = values.pop("last_sale_date")
        values.pop("demand_through")
        exported[product["code"]] = {
            "fingerprint": fingerprint(conn, product, through),
            "days_since_last_sale": (through - date.fromisoformat(last_sale)).days if last_sale else None,
            "arima_order": list(policy.arima_order) if policy.arima_order else None,
            "forecast": cached_forecast(conn, product["id"], policy.demand_through, FORECAST_CACHE_DAYS),
            "policy": values,
        }
    return exported


def load_policies(conn: sqlite3.Connection, path: Path | None = None) -> int:
    """Cache every precomputed policy whose fingerprint matches the database. Returns how many. Commits."""
    path = path or policies_path()
    if not path.exists():
        return 0
    saved = json.loads(path.read_text())
    through = last_complete_shop_day()
    loaded = 0
    for row in conn.execute("SELECT * FROM products").fetchall():
        product = dict(row)
        entry = saved.get(product["code"])
        if entry is None or entry["fingerprint"] != fingerprint(conn, product, through):
            continue
        days = entry["days_since_last_sale"]
        policy = InventoryPolicy(
            **entry["policy"],
            demand_through=through.isoformat(),
            last_sale_date=(through - timedelta(days=days)).isoformat() if days is not None else None,
            arima_order=tuple(entry["arima_order"]) if entry["arima_order"] else None,
            forecast=tuple(entry["forecast"]) if entry.get("forecast") else None,
        )
        save_policy(conn, product["id"], policy)
        loaded += 1
    conn.commit()
    return loaded


def build(path: Path) -> None:
    """Seed a throwaway database, compute every policy, and write them to `path`."""
    from scripts.generate_mock_data import populate

    with tempfile.TemporaryDirectory() as tmp:
        os.environ["INVENTORY_DB"] = str(Path(tmp) / "demo.db")
        with db.connection() as conn:
            db.init_db(conn)
            populate(conn)
            started = time.monotonic()
            exported = export_policies(conn)
    path.write_text(json.dumps(exported, indent=1))
    print(f"Wrote {len(exported)} precomputed policies to {path} in {time.monotonic() - started:.0f} s")


if __name__ == "__main__":
    build(Path(sys.argv[1]) if len(sys.argv) > 1 else policies_path())
