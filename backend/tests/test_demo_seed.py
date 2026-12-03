"""The hosted demo seeds itself at startup with data that ends yesterday."""
from datetime import timedelta

from fastapi.testclient import TestClient

from scripts.generate_mock_data import shop_now


def test_startup_without_flag_leaves_database_empty(client):
    assert client.get("/api/products").json() == []


def test_startup_with_flag_seeds_sales_ending_yesterday(tmp_path, monkeypatch):
    monkeypatch.setenv("INVENTORY_DB", str(tmp_path / "demo.db"))
    monkeypatch.setenv("SEED_DEMO_DATA", "1")

    from main import app
    with TestClient(app) as client:
        products = client.get("/api/products").json()
        assert len(products) == 15

        sales = client.get(f"/api/sales/{products[0]['id']}").json()
        yesterday = (shop_now().date() - timedelta(days=1)).isoformat()
        assert sales[-1]["sale_date"] == yesterday

    # A restart on the same database must not seed a second time.
    with TestClient(app) as client:
        assert len(client.get("/api/products").json()) == 15
