"""SQLite connection handling and schema."""
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Annotated, Iterator

from fastapi import Depends

DEFAULT_DATABASE = Path(__file__).parent / "inventory.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    category TEXT,
    unit TEXT,
    unit_cost REAL,
    ordering_cost REAL,
    holding_cost_percentage REAL,
    lead_time_days INTEGER,
    current_stock INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS sales_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER,
    sale_date DATE,
    quantity INTEGER,
    FOREIGN KEY (product_id) REFERENCES products(id)
);

CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER,
    transaction_type TEXT,
    quantity INTEGER,
    transaction_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    note TEXT,
    FOREIGN KEY (product_id) REFERENCES products(id)
);

-- One cached Inventory Policy per Product (ADR 0002). basis is 'forecast', 'history',
-- or NULL when there are too few Sales for a policy. demand_through is the last Shop Day
-- of the Demand series the row was computed from; stale = 1 means its inputs changed.
CREATE TABLE IF NOT EXISTS inventory_policies (
    product_id INTEGER PRIMARY KEY,
    basis TEXT,
    demand_through DATE NOT NULL,
    last_sale_date DATE,
    stale INTEGER NOT NULL DEFAULT 0,
    reorder_point INTEGER,
    safety_stock INTEGER,
    eoq INTEGER,
    avg_daily_demand REAL NOT NULL,
    demand_std REAL NOT NULL,
    annual_demand REAL NOT NULL,
    lead_time_demand REAL NOT NULL,
    planning_horizon_days INTEGER NOT NULL,
    arima_p INTEGER,
    arima_d INTEGER,
    arima_q INTEGER,
    computed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
);

-- The Forecast that came with a cached policy (JSON lists), so /api/forecast doesn't refit.
-- Valid only while it matches the policy's demand_through.
CREATE TABLE IF NOT EXISTS policy_forecasts (
    product_id INTEGER PRIMARY KEY,
    demand_through DATE NOT NULL,
    forecast_values TEXT NOT NULL,
    forecast_intervals TEXT NOT NULL,
    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
);
"""


def database_path() -> str:
    """The SQLite file to use; override with the INVENTORY_DB environment variable."""
    return os.environ.get("INVENTORY_DB", str(DEFAULT_DATABASE))


def connect() -> sqlite3.Connection:
    # check_same_thread=False: FastAPI may open the connection in one worker thread
    # and run the endpoint in another. Each request still gets its own connection.
    # timeout: the policy warm-up thread may be writing while a request writes too.
    conn = sqlite3.connect(database_path(), check_same_thread=False, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def connection() -> Iterator[sqlite3.Connection]:
    """A connection that is always closed. Uncommitted changes are discarded."""
    conn = connect()
    try:
        yield conn
    finally:
        conn.close()


def get_db() -> Iterator[sqlite3.Connection]:
    """FastAPI dependency: one connection per request."""
    with connection() as conn:
        yield conn


DbConnection = Annotated[sqlite3.Connection, Depends(get_db)]


def init_db(conn: sqlite3.Connection | None = None) -> None:
    """Create any missing tables."""
    if conn is not None:
        conn.executescript(SCHEMA)
        return
    with connection() as own_conn:
        own_conn.executescript(SCHEMA)
