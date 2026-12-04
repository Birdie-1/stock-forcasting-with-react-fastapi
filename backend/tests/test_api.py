"""API behavior, including the domain decisions in GLOSSARY.md and docs/adr/."""
from datetime import timedelta

from shopday import last_complete_shop_day, shop_today
from tests.conftest import add_daily_sales, make_product


def upload_csv(client, csv, mode):
    return client.post("/api/sales/upload", files={"file": ("sales.csv", csv, "text/csv")}, data={"mode": mode})


# --- Products -----------------------------------------------------------------

def test_create_and_get_product(client):
    product_id = make_product(client, code="DRK001", name="Drinking water")
    product = client.get(f"/api/products/{product_id}").json()
    assert product["code"] == "DRK001"
    assert product["name"] == "Drinking water"
    assert product["current_stock"] == 0


def test_duplicate_product_code_is_rejected(client):
    make_product(client, code="DUP")
    response = client.post("/api/products", json={"code": "DUP", "name": "Again", "unit_cost": 1})
    assert response.status_code == 400


def test_unknown_product_is_404(client):
    assert client.get("/api/products/999").status_code == 404
    assert client.delete("/api/products/999").status_code == 404


def test_search_matches_code_name_or_category(client):
    make_product(client, code="DRK001", name="Drinking water", category="Drinks")
    make_product(client, code="SNK001", name="Potato chips", category="Snacks")
    assert [p["code"] for p in client.get("/api/products", params={"search": "drk"}).json()] == ["DRK001"]
    assert [p["code"] for p in client.get("/api/products", params={"search": "snack"}).json()] == ["SNK001"]
    assert len(client.get("/api/products").json()) == 2


def test_update_changes_only_given_fields_and_ignores_nulls(client):
    product_id = make_product(client, name="Old", lead_time_days=7)
    response = client.put(f"/api/products/{product_id}", json={"name": "New", "category": None})
    assert response.status_code == 200
    product = client.get(f"/api/products/{product_id}").json()
    assert product["name"] == "New"
    assert product["category"] == "Test"
    assert product["lead_time_days"] == 7


def test_update_with_no_fields_is_rejected(client):
    product_id = make_product(client)
    assert client.put(f"/api/products/{product_id}", json={}).status_code == 400


def test_update_unknown_product_is_404(client):
    assert client.put("/api/products/999", json={"name": "X"}).status_code == 404


def test_delete_product_without_history(client):
    product_id = make_product(client)
    assert client.delete(f"/api/products/{product_id}").status_code == 200
    assert client.get(f"/api/products/{product_id}").status_code == 404


def test_delete_is_blocked_for_a_product_with_sales(client):
    product_id = make_product(client)
    add_daily_sales(client, product_id, [1])
    response = client.delete(f"/api/products/{product_id}")
    assert response.status_code == 409
    assert client.get(f"/api/products/{product_id}").status_code == 200


def test_delete_is_blocked_for_a_product_with_transactions(client):
    product_id = make_product(client)
    client.post("/api/transactions", json={"product_id": product_id, "transaction_type": "in", "quantity": 1})
    assert client.delete(f"/api/products/{product_id}").status_code == 409


def test_products_carry_one_stock_status(client):
    out = make_product(client, code="OUT", current_stock=0)
    reorder = make_product(client, code="REORDER", current_stock=60)
    make_product(client, code="NOSALES", current_stock=3)  # few units but no Sales: Healthy, no `< 10` rule
    full = make_product(client, code="FULL", current_stock=500)
    for product_id in (out, reorder, full):
        add_daily_sales(client, product_id, [10] * 5)  # history basis: ROP = 70

    by_code = {p["code"]: p for p in client.get("/api/products").json()}
    assert {code: p["stock_status"] for code, p in by_code.items()} == {
        "OUT": "out_of_stock", "REORDER": "reorder", "NOSALES": "healthy", "FULL": "healthy",
    }
    assert by_code["REORDER"]["reorder_point"] == 70
    assert by_code["NOSALES"]["reorder_point"] is None
    assert client.get(f"/api/products/{reorder}").json()["stock_status"] == "reorder"


# --- Transactions -------------------------------------------------------------

def test_stock_in_increases_stock(client):
    product_id = make_product(client, current_stock=10)
    response = client.post("/api/transactions", json={"product_id": product_id, "transaction_type": "in", "quantity": 5})
    assert response.json()["new_stock"] == 15
    assert client.get(f"/api/products/{product_id}").json()["current_stock"] == 15
    assert client.get(f"/api/sales/{product_id}").json() == []


def test_stock_out_decreases_stock_and_records_a_sale_on_todays_shop_day(client):
    product_id = make_product(client, current_stock=10)
    response = client.post("/api/transactions", json={"product_id": product_id, "transaction_type": "out", "quantity": 4})
    assert response.json()["new_stock"] == 6
    sales = client.get(f"/api/sales/{product_id}").json()
    assert [(s["sale_date"], s["quantity"]) for s in sales] == [(shop_today().isoformat(), 4)]


def test_stock_out_beyond_on_hand_is_rejected(client):
    product_id = make_product(client, current_stock=3)
    response = client.post("/api/transactions", json={"product_id": product_id, "transaction_type": "out", "quantity": 4})
    assert response.status_code == 400
    assert client.get(f"/api/products/{product_id}").json()["current_stock"] == 3


def test_invalid_transaction_type_is_rejected(client):
    product_id = make_product(client)
    response = client.post("/api/transactions", json={"product_id": product_id, "transaction_type": "lost", "quantity": 1})
    assert response.status_code == 400


def test_transaction_for_unknown_product_is_404(client):
    response = client.post("/api/transactions", json={"product_id": 999, "transaction_type": "in", "quantity": 1})
    assert response.status_code == 404


def test_transaction_log_joins_product_and_filters(client):
    a = make_product(client, code="A")
    b = make_product(client, code="B")
    client.post("/api/transactions", json={"product_id": a, "transaction_type": "in", "quantity": 1})
    client.post("/api/transactions", json={"product_id": b, "transaction_type": "in", "quantity": 2})
    assert len(client.get("/api/transactions").json()) == 2
    only_b = client.get("/api/transactions", params={"product_id": b}).json()
    assert [(t["product_code"], t["quantity"]) for t in only_b] == [("B", 2)]


# --- Sales --------------------------------------------------------------------

def test_bulk_sales_do_not_touch_stock(client):
    product_id = make_product(client, current_stock=50)
    add_daily_sales(client, product_id, [5, 6, 7])
    assert len(client.get(f"/api/sales/{product_id}").json()) == 3
    assert client.get(f"/api/products/{product_id}").json()["current_stock"] == 50


def test_bulk_sales_for_unknown_product_are_rejected(client):
    """Foreign keys are enforced."""
    response = client.post("/api/sales/bulk", json=[{"product_id": 999, "sale_date": "2024-01-01", "quantity": 1}])
    assert response.status_code == 400


def test_csv_backfill_records_sales_only(client):
    product_id = make_product(client, code="DRK001", current_stock=100)
    csv = "product_code,date,quantity\nDRK001,2024-01-01,25\nDRK001,2024-01-02,5\n"
    response = upload_csv(client, csv, "backfill")
    assert response.status_code == 200, response.text
    assert response.json()["imported"] == 2
    assert client.get(f"/api/products/{product_id}").json()["current_stock"] == 100
    assert client.get("/api/transactions").json() == []
    assert [s["sale_date"] for s in client.get(f"/api/sales/{product_id}").json()] == ["2024-01-01", "2024-01-02"]


def test_csv_record_writes_a_stock_out_per_sale_on_its_shop_day(client):
    product_id = make_product(client, code="DRK001", current_stock=100)
    csv = "product_code,date,quantity\nDRK001,2024-01-01,25\nDRK001,2024-01-02,5\n"
    response = upload_csv(client, csv, "record")
    assert response.status_code == 200, response.text
    assert client.get(f"/api/products/{product_id}").json()["current_stock"] == 70
    transactions = client.get("/api/transactions", params={"product_id": product_id}).json()
    assert {t["note"] for t in transactions} == {"Auto-imported from CSV"}
    # Midday Bangkok time, stored in UTC.
    assert sorted(t["transaction_date"] for t in transactions) == ["2024-01-01 05:00:00", "2024-01-02 05:00:00"]


def test_csv_upload_is_all_or_nothing(client):
    product_id = make_product(client, code="DRK001", current_stock=100)
    tomorrow = (shop_today() + timedelta(days=1)).isoformat()
    csv = (
        "product_code,date,quantity\n"
        "DRK001,2024-01-01,25\n"
        "NOPE,2024-01-01,30\n"
        "DRK001,01/02/2024,5\n"
        f"DRK001,{tomorrow},5\n"
        "DRK001,2024-01-03,-2\n"
    )
    response = upload_csv(client, csv, "backfill")
    assert response.status_code == 400
    detail = response.json()["detail"]
    assert "4 problem" in detail
    for fragment in ("line 3", "NOPE", "line 4", "line 5", "future", "line 6"):
        assert fragment in detail
    assert client.get(f"/api/sales/{product_id}").json() == []


def test_csv_record_cannot_take_stock_below_zero(client):
    product_id = make_product(client, code="DRK001", current_stock=10)
    csv = "product_code,date,quantity\nDRK001,2024-01-01,6\nDRK001,2024-01-02,6\n"
    response = upload_csv(client, csv, "record")
    assert response.status_code == 400
    assert "only 10 on hand" in response.json()["detail"]
    assert client.get(f"/api/products/{product_id}").json()["current_stock"] == 10
    assert client.get(f"/api/sales/{product_id}").json() == []


def test_csv_upload_needs_a_valid_mode(client):
    make_product(client, code="DRK001")
    csv = "product_code,date,quantity\nDRK001,2024-01-01,1\n"
    assert client.post("/api/sales/upload", files={"file": ("s.csv", csv, "text/csv")}).status_code == 422
    assert upload_csv(client, csv, "import").status_code == 422


def test_csv_upload_requires_columns(client):
    csv = "code,day,qty\nDRK001,2024-01-01,25\n"
    response = upload_csv(client, csv, "backfill")
    assert response.status_code == 400
    assert "product_code" in response.json()["detail"]


# --- Forecast -----------------------------------------------------------------

def test_forecast_for_unknown_product_is_404(client):
    assert client.get("/api/forecast/999").status_code == 404


def test_forecast_shape_with_a_forecast_driven_policy(client):
    product_id = make_product(client, current_stock=10, lead_time_days=7)
    pattern = [8, 12, 10, 9, 11, 13, 7]
    add_daily_sales(client, product_id, pattern * 6)  # 42 days, mean 10
    response = client.get(f"/api/forecast/{product_id}", params={"periods": 14})
    assert response.status_code == 200
    body = response.json()

    assert body["stock_status"] == "reorder"
    assert body["product"]["id"] == product_id

    forecast = body["forecast"]
    assert len(forecast["dates"]) == len(forecast["values"]) == len(forecast["confidence_intervals"]) == 14
    assert forecast["dates"][0] == (shop_today() + timedelta(days=1)).isoformat()  # starts tomorrow
    assert set(forecast["arima_params"]) == {"p", "d", "q"}

    policy = body["inventory_policy"]
    assert policy["basis"] == "forecast"
    assert policy["arima_params"] == forecast["arima_params"]
    assert policy["planning_horizon_days"] == 30
    assert policy["demand_through"] == last_complete_shop_day().isoformat()
    for quantity in ("reorder_point", "safety_stock", "eoq"):
        assert isinstance(policy[quantity], int)
    assert policy["reorder_point"] >= policy["lead_time_demand"]


def test_forecast_length_does_not_change_the_policy(client):
    product_id = make_product(client)
    add_daily_sales(client, product_id, [8, 12, 10, 9, 11, 13, 7] * 6)
    short = client.get(f"/api/forecast/{product_id}", params={"periods": 7}).json()
    long = client.get(f"/api/forecast/{product_id}", params={"periods": 90}).json()
    assert len(long["forecast"]["values"]) == 90
    assert short["inventory_policy"] == long["inventory_policy"]


def test_forecast_falls_back_to_history_below_ten_sales(client):
    product_id = make_product(client, current_stock=500)
    add_daily_sales(client, product_id, [10] * 9)
    response = client.get(f"/api/forecast/{product_id}")
    assert response.status_code == 200
    body = response.json()
    assert body["forecast"] is None
    assert body["stock_status"] == "healthy"
    policy = body["inventory_policy"]
    assert policy["basis"] == "history"
    assert (policy["reorder_point"], policy["safety_stock"], policy["eoq"]) == (70, 0, 428)  # EOQ 427.2 rounded up
    assert policy["arima_params"] is None


def test_forecast_without_enough_sales_for_a_reorder_point(client):
    product_id = make_product(client, current_stock=0)
    add_daily_sales(client, product_id, [10])
    body = client.get(f"/api/forecast/{product_id}").json()
    assert body["inventory_policy"]["basis"] is None
    assert body["inventory_policy"]["reorder_point"] is None
    assert body["stock_status"] == "out_of_stock"


# --- Dashboard & analytics ----------------------------------------------------

def test_dashboard_lists_out_of_stock_then_reorder_products(client):
    low = make_product(client, code="LOW", current_stock=5)
    make_product(client, code="NOSALES", current_stock=0)  # Out of Stock even without Sales
    make_product(client, code="FULL", current_stock=1000)
    add_daily_sales(client, low, [10] * 9)  # history basis: ROP 70, EOQ 428
    client.post("/api/transactions", json={"product_id": low, "transaction_type": "in", "quantity": 1})

    body = client.get("/api/dashboard").json()
    assert body["total_products"] == 3
    assert body["total_stock_value"] == 100600  # (6 + 1000) units * 100
    assert len(body["recent_transactions"]) == 1
    assert body["stock_status_counts"] == {"out_of_stock": 1, "reorder": 1, "healthy": 1}
    assert [(p["code"], p["stock_status"]) for p in body["reorder_products"]] == [
        ("NOSALES", "out_of_stock"), ("LOW", "reorder"),
    ]
    flagged = body["reorder_products"][1]
    assert (flagged["reorder_point"], flagged["eoq"]) == (70, 428)


def test_analytics_summaries(client):
    out = make_product(client, code="OUT", category="A", current_stock=0)
    low = make_product(client, code="LOW", category="A", current_stock=5)
    make_product(client, code="FULL", category="B", current_stock=1000)
    add_daily_sales(client, low, [10] * 9)
    add_daily_sales(client, out, [1, 1])

    body = client.get("/api/analytics").json()
    assert body["stock_status_counts"] == {"healthy": 1, "reorder": 1, "out_of_stock": 1}
    assert sum(day["total_qty"] for day in body["sales_trends"]) == 92
    assert body["top_products"][0] == {"name": "Test Product", "total_qty": 90}
    assert {c["category"]: c["value"] for c in body["category_value"]} == {"A": 500, "B": 100000}


def test_inventory_turnover_uses_the_last_365_shop_days(client):
    product_id = make_product(client, current_stock=100, unit_cost=10)  # stock value 1000
    add_daily_sales(client, product_id, [50])                          # 500 at cost, yesterday
    old_day = shop_today() - timedelta(days=365)                        # one day outside the window
    add_daily_sales(client, product_id, [10_000], end=old_day)
    assert client.get("/api/analytics").json()["inventory_turnover"] == 0.5
