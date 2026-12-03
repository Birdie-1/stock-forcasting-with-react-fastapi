"""The hosted demo seeds itself at startup with data that ends yesterday."""
from datetime import timedelta

from fastapi.testclient import TestClient

from db import connection
from scripts.generate_mock_data import shop_now


def product_ids():
    # Straight from the database: /api/products would compute 15 Inventory Policies (~1 minute).
    with connection() as conn:
        return [row[0] for row in conn.execute("SELECT id FROM products ORDER BY id")]


def test_startup_without_flag_leaves_database_empty(client):
    assert client.get("/api/products").json() == []


def test_startup_with_flag_seeds_sales_ending_yesterday(tmp_path, monkeypatch):
    monkeypatch.setenv("INVENTORY_DB", str(tmp_path / "demo.db"))
    monkeypatch.setenv("SEED_DEMO_DATA", "1")
    monkeypatch.setenv("POLICY_WARM_UP", "0")  # 15 ARIMA grid searches would take a minute

    import scripts.demo_policies

    loads = []
    monkeypatch.setattr(scripts.demo_policies, "load_policies", lambda conn: loads.append(conn) or 0)

    from main import app
    with TestClient(app) as client:
        assert len(loads) == 1  # precomputed policies are loaded right after seeding
        ids = product_ids()
        assert len(ids) == 15

        sales = client.get(f"/api/sales/{ids[0]}").json()
        yesterday = (shop_now().date() - timedelta(days=1)).isoformat()
        assert sales[-1]["sale_date"] == yesterday

    # A restart on the same database must not seed a second time.
    with TestClient(app):
        assert len(product_ids()) == 15
    assert len(loads) == 1  # not after a restart that didn't seed
