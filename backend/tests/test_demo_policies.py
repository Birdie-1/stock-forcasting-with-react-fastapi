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
    product_id = make_product(client, code="DRK001")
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


def test_changed_demand_refits_only_the_saved_arima_order(client, tmp_path, monkeypatch):
    """The calendar-based seed differs every day: reuse the saved order instead of a grid search."""
    product_id = make_product(client, code="DRK001")
    add_daily_sales(client, product_id, PATTERN)
    export_to(tmp_path / "p.json")
    saved_order = tuple(json.loads((tmp_path / "p.json").read_text())["DRK001"]["arima_order"])

    clear_cache()
    with connection() as conn:  # a later seed: same Product, different quantities
        conn.execute("UPDATE sales_history SET quantity = quantity + 1 WHERE id % 3 = 0")
        conn.commit()

        import forecasting
        fitted = []
        real_fit = forecasting.fit_arima
        monkeypatch.setattr(forecasting, "fit_arima", lambda series, order: fitted.append(order) or real_fit(series, order))
        assert demo_policies.load_policies(conn, tmp_path / "p.json") == 1

    assert fitted == [saved_order]  # one fit, no grid search
    loaded = cached_policy(product_id)
    assert loaded["basis"] == "forecast"
    assert (loaded["arima_p"], loaded["arima_d"], loaded["arima_q"]) == saved_order
    assert loaded["demand_through"] == last_complete_shop_day().isoformat()


def fake_populate(conn, end):
    """One Product whose quantities depend on the end date, like the calendar-based seed."""
    cursor = conn.execute(
        "INSERT INTO products (code, name, unit_cost, ordering_cost, holding_cost_percentage, lead_time_days) "
        "VALUES ('DRK001', 'Water', 5, 120, 0.25, 2)"
    )
    shift = end.toordinal() % 7
    quantities = PATTERN[shift:] + PATTERN[:shift]
    conn.executemany(
        "INSERT INTO sales_history (product_id, sale_date, quantity) VALUES (?, ?, ?)",
        [(cursor.lastrowid, (end - timedelta(days=len(quantities) - 1 - i)).isoformat(), q)
         for i, q in enumerate(quantities)],
    )
    conn.commit()


def test_build_saves_a_variant_per_upcoming_day_and_a_later_start_reuses_it(client, tmp_path, monkeypatch):
    import scripts.generate_mock_data
    monkeypatch.setattr(scripts.generate_mock_data, "populate", fake_populate)
    demo_policies.build(tmp_path / "p.json", days=3)

    saved = json.loads((tmp_path / "p.json").read_text())["DRK001"]
    assert len(saved["variants"]) == 3
    assert saved["arima_order"] is not None

    two_days_later = last_complete_shop_day() + timedelta(days=2)
    monkeypatch.setattr(demo_policies, "last_complete_shop_day", lambda: two_days_later)
    with connection() as conn:  # a container starting two days after the build
        fake_populate(conn, two_days_later)
        product_id = conn.execute("SELECT id FROM products WHERE code = 'DRK001'").fetchone()[0]
        computed = []
        monkeypatch.setattr(demo_policies, "compute_inventory_policy", lambda *a, **k: computed.append(a))
        assert demo_policies.load_policies(conn, tmp_path / "p.json") == 1

    assert computed == []  # matched a saved variant: no ARIMA at startup
    loaded = cached_policy(product_id)
    assert loaded["demand_through"] == two_days_later.isoformat()
    assert loaded["basis"] == "forecast"
