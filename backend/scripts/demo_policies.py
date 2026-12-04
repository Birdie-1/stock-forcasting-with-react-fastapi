"""Precomputed Inventory Policies for the demo seed, so a cold start doesn't run 15 ARIMA grid searches.

The demo seed follows the real calendar (weekends, seasons, paydays), so its
daily quantities depend on the day it is generated. The Docker image is built
once, but a container seeds itself on every start, often days or weeks later.

So the build seeds the data for each of the next DEMO_POLICY_DAYS days and saves
every Product's policy for each of them, keyed by a fingerprint of its inputs
(cost/lead-time fields and the daily Demand series). The first day runs the full
grid search; the later days reuse the ARIMA order it chose (ADR 0003).

At startup, load_policies() looks up each Product's fingerprint:
- a saved variant matches: its policy and Forecast are loaded as is (no ARIMA),
- none matches (the image is older than DEMO_POLICY_DAYS, or the data changed):
  the policy is recomputed from the current data, fitting only the saved ARIMA
  order (one fit instead of a grid search; the grid search still runs if that
  order gives no usable fit),
- no saved ARIMA order: left for the normal warm-up.
Nothing is ever loaded for data it wasn't computed from.

Build the file (the Dockerfile does this):  python -m scripts.demo_policies [path]
"""
import hashlib
import json
import logging
import os
import sqlite3
import sys
import tempfile
import time
from datetime import date, timedelta
from pathlib import Path

import db
from forecasting import daily_demand
from inventory import FORECAST_CACHE_DAYS, InventoryPolicy, compute_inventory_policy
from policies import POLICY_FIELDS, cached_forecast, get_inventory_policy, save_policy
from shopday import last_complete_shop_day

log = logging.getLogger(__name__)

DEFAULT_PATH = Path(__file__).resolve().parent.parent / "demo_policies.json"
DEFAULT_DAYS = 30           # days ahead the build precomputes
FORECAST_DECIMALS = 3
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


def _variant(conn: sqlite3.Connection, product: dict, policy: InventoryPolicy) -> tuple[str, dict]:
    """A policy as saved in the file: (fingerprint, everything needed to restore it on a later date)."""
    through = date.fromisoformat(policy.demand_through)
    values = {name: getattr(policy, name) for name in POLICY_FIELDS}
    last_sale = values.pop("last_sale_date")
    values.pop("demand_through")
    forecast = None
    if policy.forecast is not None:
        forecast_values, intervals = policy.forecast
        forecast = [
            [round(v, FORECAST_DECIMALS) for v in forecast_values[:FORECAST_CACHE_DAYS]],
            [[round(lo, FORECAST_DECIMALS), round(hi, FORECAST_DECIMALS)] for lo, hi in intervals[:FORECAST_CACHE_DAYS]],
        ]
    return fingerprint(conn, product, through), {
        "days_since_last_sale": (through - date.fromisoformat(last_sale)).days if last_sale else None,
        "arima_order": list(policy.arima_order) if policy.arima_order else None,
        "policy": values,
        "forecast": forecast,
    }


def _add(exported: dict, product: dict, fp: str, variant: dict, order) -> None:
    entry = exported.setdefault(product["code"], {"arima_order": list(order) if order else None, "variants": {}})
    entry["variants"][fp] = variant


def export_policies(conn: sqlite3.Connection) -> dict:
    """Every Product's current policy (computed now if needed), keyed by product code."""
    exported = {}
    for row in conn.execute("SELECT * FROM products ORDER BY id").fetchall():
        product = dict(row)
        policy = get_inventory_policy(conn, product)
        cached = cached_forecast(conn, product["id"], policy.demand_through, FORECAST_CACHE_DAYS)
        policy.forecast = tuple(cached) if cached else None
        fp, variant = _variant(conn, product, policy)
        _add(exported, product, fp, variant, policy.arima_order)
    return exported


def load_policies(conn: sqlite3.Connection, path: Path | None = None) -> int:
    """Cache a policy for each Product with a usable precomputed entry. Returns how many. Commits.

    A saved variant with a matching fingerprint is loaded as is; otherwise the saved
    ARIMA order is refitted on the current data (see the module docstring).
    """
    path = path or policies_path()
    if not path.exists():
        return 0
    saved = json.loads(path.read_text())
    through = last_complete_shop_day()
    started = time.monotonic()
    reused = refitted = 0
    for row in conn.execute("SELECT * FROM products").fetchall():
        product = dict(row)
        entry = saved.get(product["code"])
        if entry is None:
            continue
        order = tuple(entry["arima_order"]) if entry["arima_order"] else None
        variant = entry["variants"].get(fingerprint(conn, product, through))
        if variant is not None:
            days = variant["days_since_last_sale"]
            policy = InventoryPolicy(
                **variant["policy"],
                demand_through=through.isoformat(),
                last_sale_date=(through - timedelta(days=days)).isoformat() if days is not None else None,
                arima_order=tuple(variant["arima_order"]) if variant["arima_order"] else None,
                forecast=tuple(variant["forecast"]) if variant["forecast"] else None,
            )
            reused += 1
        elif order is not None:
            policy = compute_inventory_policy(product, _sales(conn, product["id"]), through,
                                              preferred_orders=[order])
            refitted += 1
        else:
            continue
        save_policy(conn, product["id"], policy)
    conn.commit()
    log.info("Demo policies: %d reused, %d refitted with their saved ARIMA order in %.1f s",
             reused, refitted, time.monotonic() - started)
    return reused + refitted


def _sales(conn: sqlite3.Connection, product_id: int) -> list[dict]:
    return [
        dict(s) for s in conn.execute(
            "SELECT sale_date, quantity FROM sales_history WHERE product_id = ? ORDER BY sale_date",
            (product_id,),
        )
    ]


def build(path: Path, days: int | None = None) -> None:
    """Seed the demo data for each of the next `days` days, compute every policy, write them to `path`."""
    from scripts.generate_mock_data import populate

    days = days if days is not None else int(os.environ.get("DEMO_POLICY_DAYS", DEFAULT_DAYS))
    started = time.monotonic()
    exported: dict = {}
    first_day = last_complete_shop_day()
    previous_db = os.environ.get("INVENTORY_DB")
    try:
        for offset in range(days):
            through = first_day + timedelta(days=offset)
            with tempfile.TemporaryDirectory() as tmp:
                os.environ["INVENTORY_DB"] = str(Path(tmp) / "demo.db")
                with db.connection() as conn:
                    db.init_db(conn)
                    populate(conn, end=through)
                    for row in conn.execute("SELECT * FROM products ORDER BY id").fetchall():
                        product = dict(row)
                        saved_order = exported.get(product["code"], {}).get("arima_order")
                        policy = compute_inventory_policy(
                            product, _sales(conn, product["id"]), through,
                            preferred_orders=[tuple(saved_order)] if saved_order else None,
                        )
                        fp, variant = _variant(conn, product, policy)
                        _add(exported, product, fp, variant, policy.arima_order)
    finally:
        if previous_db is None:
            os.environ.pop("INVENTORY_DB", None)
        else:
            os.environ["INVENTORY_DB"] = previous_db
    path.write_text(json.dumps(exported, separators=(",", ":")))
    print(f"Wrote policies for {len(exported)} products x {days} days to {path} "
          f"({path.stat().st_size / 1e6:.1f} MB) in {time.monotonic() - started:.0f} s")


if __name__ == "__main__":
    build(Path(sys.argv[1]) if len(sys.argv) > 1 else policies_path())
