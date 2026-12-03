"""Stock Status and the cached Inventory Policy (ADR 0002)."""
from datetime import timedelta

import pytest

import policies
from db import connection
from shopday import last_complete_shop_day, shop_today
from tests.conftest import add_daily_sales, make_product


@pytest.mark.parametrize("on_hand, reorder_point, status", [
    (0, 70, "out_of_stock"),
    (-3, None, "out_of_stock"),
    (70, 70, "reorder"),
    (1, 70, "reorder"),
    (71, 70, "healthy"),
    (5, None, "healthy"),  # no Reorder Point: never Reorder
])
def test_stock_status_precedence(on_hand, reorder_point, status):
    assert policies.stock_status(on_hand, reorder_point) == status


@pytest.fixture
def computations(monkeypatch):
    """Counts how often a policy is actually computed rather than read from the cache."""
    calls = []
    real = policies.compute_inventory_policy

    def counting(product, sales, through):
        calls.append(product["id"])
        return real(product, sales, through)

    monkeypatch.setattr(policies, "compute_inventory_policy", counting)
    return calls


def test_policy_is_cached_across_requests(client, computations):
    product_id = make_product(client)
    add_daily_sales(client, product_id, [10] * 5)
    client.get(f"/api/forecast/{product_id}")
    client.get("/api/dashboard")
    client.get("/api/products")
    assert computations == [product_id]


def test_backfilled_sale_inside_the_series_makes_the_policy_stale(client, computations):
    product_id = make_product(client)
    add_daily_sales(client, product_id, [10] * 5)
    client.get(f"/api/forecast/{product_id}")
    add_daily_sales(client, product_id, [30], end=last_complete_shop_day() - timedelta(days=10))
    policy = client.get(f"/api/forecast/{product_id}").json()["inventory_policy"]
    assert computations == [product_id, product_id]
    assert policy["avg_daily_demand"] == pytest.approx(80 / 11)


def test_todays_stock_out_keeps_the_cached_policy(client, computations):
    """The Demand series ends yesterday, so a Sale dated today changes nothing until tomorrow."""
    product_id = make_product(client, current_stock=100)
    add_daily_sales(client, product_id, [10] * 5)
    client.get(f"/api/forecast/{product_id}")
    client.post("/api/transactions", json={"product_id": product_id, "transaction_type": "out", "quantity": 40})
    body = client.get(f"/api/forecast/{product_id}").json()
    assert computations == [product_id]
    assert body["stock_status"] == "reorder"  # Stock Status uses live On-hand Stock


def test_changing_a_policy_input_makes_it_stale(client, computations):
    product_id = make_product(client)
    add_daily_sales(client, product_id, [10] * 5)
    client.get(f"/api/forecast/{product_id}")
    client.put(f"/api/products/{product_id}", json={"name": "Renamed", "current_stock": 3, "lead_time_days": 7})
    client.get(f"/api/forecast/{product_id}")
    assert computations == [product_id]
    client.put(f"/api/products/{product_id}", json={"lead_time_days": 14})
    policy = client.get(f"/api/forecast/{product_id}").json()["inventory_policy"]
    assert computations == [product_id, product_id]
    assert policy["reorder_point"] == 140


def test_a_new_shop_day_makes_the_policy_stale(client, computations, monkeypatch):
    product_id = make_product(client)
    add_daily_sales(client, product_id, [10] * 5)
    client.get(f"/api/forecast/{product_id}")
    monkeypatch.setattr(policies, "last_complete_shop_day", lambda: shop_today())
    policy = client.get(f"/api/forecast/{product_id}").json()["inventory_policy"]
    assert computations == [product_id, product_id]
    assert policy["demand_through"] == shop_today().isoformat()
    assert policy["avg_daily_demand"] == pytest.approx(50 / 6)  # today counts as zero Demand


def test_warm_up_fills_the_cache_for_every_product(client, computations):
    ids = [make_product(client, code=f"P{i}") for i in range(3)]
    add_daily_sales(client, ids[0], [10] * 5)
    assert policies.warm_up() == 3
    with connection() as conn:
        cached = conn.execute("SELECT COUNT(*) FROM inventory_policies WHERE stale = 0").fetchone()[0]
    assert cached == 3
    client.get("/api/dashboard")
    assert sorted(computations) == ids  # the dashboard read everything from the cache


def test_deleting_a_product_removes_its_cached_policy(client):
    product_id = make_product(client)
    client.get(f"/api/products/{product_id}")  # caches a policy with no basis
    assert client.delete(f"/api/products/{product_id}").status_code == 200
    with connection() as conn:
        assert conn.execute("SELECT COUNT(*) FROM inventory_policies").fetchone()[0] == 0


def test_startup_runs_the_warm_up_in_the_background(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from main import app

    monkeypatch.setenv("INVENTORY_DB", str(tmp_path / "startup.db"))
    monkeypatch.delenv("POLICY_WARM_UP", raising=False)
    stops = []
    monkeypatch.setattr(policies, "warm_up", lambda stop: stops.append(stop))
    with TestClient(app):
        pass
    assert len(stops) == 1 and stops[0].is_set()  # ran, and was told to stop at shutdown


def test_forecast_is_served_from_the_cache_and_matches_a_refit(client, monkeypatch):
    import routes.forecast

    product_id = make_product(client)
    add_daily_sales(client, product_id, [8, 12, 10, 9, 11, 13, 7] * 6)
    client.get(f"/api/forecast/{product_id}")  # computes the policy and stores its Forecast

    with monkeypatch.context() as patch:
        patch.setattr(routes.forecast, "fit_arima", lambda *args: pytest.fail("refit"))
        cached = client.get(f"/api/forecast/{product_id}", params={"periods": 365}).json()["forecast"]
    assert len(cached["values"]) == 365

    with connection() as conn:  # without the stored Forecast the route refits the same order
        conn.execute("DELETE FROM policy_forecasts")
        conn.commit()
    refit = client.get(f"/api/forecast/{product_id}", params={"periods": 30}).json()["forecast"]
    assert refit["values"] == pytest.approx(cached["values"][:30])
    flat = lambda intervals: [bound for pair in intervals for bound in pair]  # noqa: E731
    assert flat(refit["confidence_intervals"]) == pytest.approx(flat(cached["confidence_intervals"][:30]))
