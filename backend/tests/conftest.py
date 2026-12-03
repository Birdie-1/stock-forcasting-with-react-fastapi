from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from shopday import last_complete_shop_day


@pytest.fixture
def client(tmp_path, monkeypatch):
    """A TestClient backed by a fresh, empty SQLite database."""
    monkeypatch.setenv("INVENTORY_DB", str(tmp_path / "test.db"))
    monkeypatch.setenv("POLICY_WARM_UP", "0")  # tests call warm_up() directly when they need it

    from main import app
    with TestClient(app) as test_client:  # context manager runs startup -> init_db
        yield test_client


def make_product(client, **overrides):
    payload = {
        "code": "P001",
        "name": "Test Product",
        "category": "Test",
        "unit": "bottle",
        "unit_cost": 100.0,
        "ordering_cost": 500.0,
        "holding_cost_percentage": 0.2,
        "lead_time_days": 7,
        "current_stock": 0,
    }
    payload.update(overrides)
    response = client.post("/api/products", json=payload)
    assert response.status_code == 200, response.text
    return response.json()["id"]


def add_daily_sales(client, product_id, quantities, end=None):
    """Sales Backfill of one Sale per Shop Day, the last one dated `end` (default: yesterday)."""
    end = end or last_complete_shop_day()
    start = end - timedelta(days=len(quantities) - 1)
    sales = [
        {"product_id": product_id, "sale_date": (start + timedelta(days=i)).isoformat(), "quantity": q}
        for i, q in enumerate(quantities)
    ]
    response = client.post("/api/sales/bulk", json=sales)
    assert response.status_code == 200, response.text
