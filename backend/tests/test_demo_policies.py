"""Precomputed demo policies: computed once at image build, reused after every seed."""
import json
from datetime import timedelta

import policies
from db import connection
from inventory import compute_inventory_policy
from scripts import demo_policies
from shopday import last_complete_shop_day
from tests.conftest import add_daily_sales, make_product

PATTERN = [8, 12, 10, 9, 11, 13, 7] * 6  # 42 Sales: forecast basis


def export_to(path):
    with connection() as conn:
        path.write_text(json.dumps(demo_policies.export_policies(conn)))


def clear_cache():
    with connection() as conn:
        conn.execute("DELETE FROM inventory_policies")
        conn.commit()


def cached_policy(product_id):
    with connection() as conn:
        return dict(conn.execute("SELECT * FROM inventory_policies WHERE product_id = ?", (product_id,)).fetchone())


def test_same_sales_on_later_dates_reuse_the_policy(client, tmp_path, monkeypatch):
    """The demo seed shifts its dates every day; the policy must carry over unchanged."""
    product_id = make_product(client, code="WHI001")
    three_days_ago = last_complete_shop_day() - timedelta(days=3)
    add_daily_sales(client, product_id, PATTERN, end=three_days_ago)
    with monkeypatch.context() as patch:  # export as if today were three days ago
        patch.setattr(policies, "last_complete_shop_day", lambda: three_days_ago)
        export_to(tmp_path / "p.json")

    clear_cache()
    with connection() as conn:  # the next day's seed: same quantities, three days later
        conn.execute("UPDATE sales_history SET sale_date = date(sale_date, '+3 days')")
        conn.commit()
        assert demo_policies.load_policies(conn, tmp_path / "p.json") == 1

        product = dict(conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone())
        sales = [dict(r) for r in conn.execute("SELECT sale_date, quantity FROM sales_history")]
        fresh = compute_inventory_policy(product, sales, last_complete_shop_day())

    loaded = cached_policy(product_id)
    assert (loaded["reorder_point"], loaded["safety_stock"], loaded["eoq"]) == (
        fresh.reorder_point, fresh.safety_stock, fresh.eoq)
    assert loaded["demand_through"] == last_complete_shop_day().isoformat()
    assert loaded["last_sale_date"] == fresh.last_sale_date
    assert loaded["basis"] == "forecast"

    import routes.forecast  # the Forecast chart comes along too: no refit on a 0.15 CPU instance
    monkeypatch.setattr(routes.forecast, "fit_arima", lambda *args: None)
    forecast = client.get(f"/api/forecast/{product_id}", params={"periods": 90}).json()["forecast"]
    assert len(forecast["values"]) == 90


def test_loaded_policies_are_served_without_recomputing(client, tmp_path, monkeypatch):
    ids = [make_product(client, code=f"P{i}") for i in range(2)]
    add_daily_sales(client, ids[0], [10] * 5)
    export_to(tmp_path / "p.json")
    clear_cache()
    with connection() as conn:
        assert demo_policies.load_policies(conn, tmp_path / "p.json") == 2

    calls = []
    monkeypatch.setattr(policies, "compute_inventory_policy", lambda *args: calls.append(args))
    assert client.get("/api/dashboard").status_code == 200
    assert calls == []


def test_changed_inputs_are_not_loaded(client, tmp_path):
    changed_sales = make_product(client, code="SALES")
    changed_cost = make_product(client, code="COST")
    unchanged = make_product(client, code="SAME")
    for product_id in (changed_sales, changed_cost, unchanged):
        add_daily_sales(client, product_id, [10] * 5)
    export_to(tmp_path / "p.json")

    clear_cache()
    add_daily_sales(client, changed_sales, [99], end=last_complete_shop_day() - timedelta(days=2))
    client.put(f"/api/products/{changed_cost}", json={"ordering_cost": 900})
    with connection() as conn:
        assert demo_policies.load_policies(conn, tmp_path / "p.json") == 1
        assert [r[0] for r in conn.execute("SELECT product_id FROM inventory_policies")] == [unchanged]


def test_missing_file_loads_nothing(client, tmp_path):
    with connection() as conn:
        assert demo_policies.load_policies(conn, tmp_path / "missing.json") == 0
