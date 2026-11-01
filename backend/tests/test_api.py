"""Pins current API behavior (including known quirks) before the refactor.

Tests marked "current behavior" document things the domain decisions will
deliberately change later; update them then, not before.
"""
from tests.conftest import add_daily_sales, make_product


# --- Products -----------------------------------------------------------------

def test_create_and_get_product(client):
    product_id = make_product(client, code="WHI001", name="Whisky")
    product = client.get(f"/api/products/{product_id}").json()
    assert product["code"] == "WHI001"
    assert product["name"] == "Whisky"
    assert product["current_stock"] == 0


def test_duplicate_product_code_is_rejected(client):
    make_product(client, code="DUP")
    response = client.post("/api/products", json={"code": "DUP", "name": "Again", "unit_cost": 1})
    assert response.status_code == 400


def test_unknown_product_is_404(client):
    assert client.get("/api/products/999").status_code == 404
    assert client.delete("/api/products/999").status_code == 404


def test_search_matches_code_name_or_category(client):
    make_product(client, code="WHI001", name="Whisky", category="Spirits")
    make_product(client, code="BEE001", name="Beer", category="Malt")
    assert [p["code"] for p in client.get("/api/products", params={"search": "whi"}).json()] == ["WHI001"]
    assert [p["code"] for p in client.get("/api/products", params={"search": "malt"}).json()] == ["BEE001"]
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


def test_delete_product(client):
    product_id = make_product(client)
    assert client.delete(f"/api/products/{product_id}").status_code == 200
    assert client.get(f"/api/products/{product_id}").status_code == 404


# --- Transactions -------------------------------------------------------------

def test_stock_in_increases_stock(client):
    product_id = make_product(client, current_stock=10)
    response = client.post("/api/transactions", json={"product_id": product_id, "transaction_type": "in", "quantity": 5})
    assert response.json()["new_stock"] == 15
    assert client.get(f"/api/products/{product_id}").json()["current_stock"] == 15
    assert client.get(f"/api/sales/{product_id}").json() == []


def test_stock_out_decreases_stock_and_records_a_sale(client):
    product_id = make_product(client, current_stock=10)
    response = client.post("/api/transactions", json={"product_id": product_id, "transaction_type": "out", "quantity": 4})
    assert response.json()["new_stock"] == 6
    sales = client.get(f"/api/sales/{product_id}").json()
    assert [s["quantity"] for s in sales] == [4]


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


def test_csv_upload_records_sales_deducts_stock_and_skips_unknown_codes(client):
    product_id = make_product(client, code="WHI001", current_stock=100)
    csv = "product_code,date,quantity\nWHI001,2024-01-01,25\nNOPE,2024-01-01,30\nWHI001,2024-01-02,5\n"
    response = client.post("/api/sales/upload", files={"file": ("sales.csv", csv, "text/csv")})
    assert response.status_code == 200
    assert "2" in response.json()["message"]
    assert client.get(f"/api/products/{product_id}").json()["current_stock"] == 70
    transactions = client.get("/api/transactions", params={"product_id": product_id}).json()
    assert {t["note"] for t in transactions} == {"Auto-imported from CSV"}
    assert [s["sale_date"] for s in client.get(f"/api/sales/{product_id}").json()] == ["2024-01-01", "2024-01-02"]


def test_csv_upload_can_drive_stock_negative(client):
    """Current behavior: no stock check on CSV deduction."""
    product_id = make_product(client, code="WHI001", current_stock=10)
    csv = "product_code,date,quantity\nWHI001,2024-01-01,25\n"
    client.post("/api/sales/upload", files={"file": ("sales.csv", csv, "text/csv")})
    assert client.get(f"/api/products/{product_id}").json()["current_stock"] == -15


def test_csv_upload_requires_columns(client):
    csv = "code,day,qty\nWHI001,2024-01-01,25\n"
    response = client.post("/api/sales/upload", files={"file": ("sales.csv", csv, "text/csv")})
    assert response.status_code == 400
    assert "product_code" in response.json()["detail"]


# --- Forecast -----------------------------------------------------------------

def test_forecast_needs_ten_sales(client):
    product_id = make_product(client)
    add_daily_sales(client, product_id, [5] * 9)
    response = client.get(f"/api/forecast/{product_id}")
    assert response.status_code == 400


def test_forecast_for_unknown_product_is_404(client):
    assert client.get("/api/forecast/999").status_code == 404


def test_forecast_response_shape_and_history_based_metrics(client):
    product_id = make_product(client, current_stock=10, unit_cost=100, holding_cost_percentage=0.2,
                              ordering_cost=500, lead_time_days=7)
    pattern = [8, 12, 10, 9, 11, 13, 7]
    add_daily_sales(client, product_id, pattern * 6)  # 42 days, mean 10
    body = client.get(f"/api/forecast/{product_id}", params={"periods": 14}).json()

    forecast = body["forecast"]
    assert len(forecast["dates"]) == len(forecast["values"]) == len(forecast["confidence_intervals"]) == 14
    assert set(forecast["arima_params"]) == {"p", "d", "q"}

    metrics = body["metrics"]
    assert metrics["avg_daily_demand"] == 10.0
    assert metrics["annual_demand"] == 3650.0
    assert metrics["eoq"] == 427.2  # sqrt(2 * 3650 * 500 / 20)
    assert metrics["reorder_point"] == round(70 + metrics["safety_stock"], 2)
    assert metrics["stock_status"] == "ต้องสั่งซื้อ"  # current behavior: Thai string from the API


# --- Dashboard & analytics ----------------------------------------------------

def test_dashboard_lists_products_at_or_below_reorder_point(client):
    low = make_product(client, code="LOW", current_stock=5)
    make_product(client, code="NOSALES", current_stock=0)  # current behavior: not flagged
    add_daily_sales(client, low, [10] * 20)
    client.post("/api/transactions", json={"product_id": low, "transaction_type": "in", "quantity": 1})

    body = client.get("/api/dashboard").json()
    assert body["total_products"] == 2
    assert body["total_stock_value"] == 600  # 6 units * 100
    assert len(body["recent_transactions"]) == 1
    assert body["low_stock_count"] == 1
    flagged = body["low_stock_products"][0]
    assert flagged["code"] == "LOW"
    assert flagged["rop"] == 70  # truncated: 10/day * 7 days, std 0
    assert flagged["eoq"] == 427  # truncated from 427.2


def test_analytics_summaries(client):
    out = make_product(client, code="OUT", category="A", current_stock=0)
    low = make_product(client, code="LOW", category="A", current_stock=5)
    make_product(client, code="FULL", category="B", current_stock=1000)
    add_daily_sales(client, low, [10] * 20)
    add_daily_sales(client, out, [1, 1])

    body = client.get("/api/analytics").json()
    assert body["stock_health"] == {"healthy": 1, "low_stock": 1, "out_of_stock": 1}
    assert sum(day["total_qty"] for day in body["sales_trends"]) == 202
    assert body["top_products"][0] == {"name": "Test Product", "total_qty": 200}
    assert {c["category"]: c["value"] for c in body["category_value"]} == {"A": 500, "B": 100000}
    # current behavior: all-time sales value / current stock value = 20200 / 100500
    assert body["turn_rate"] == 0.2
