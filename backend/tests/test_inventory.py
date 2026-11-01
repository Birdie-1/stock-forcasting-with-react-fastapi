"""Pins the current inventory math so the refactor can't silently change it."""
import pytest

from db import connection
from inventory import calculate_eoq, calculate_rop, calculate_safety_stock, get_product_demand_metrics
from tests.conftest import add_daily_sales, make_product


def test_eoq_classic_formula():
    # sqrt(2 * 3650 * 500 / 60) = 246.64
    assert calculate_eoq(3650, 500, 60) == pytest.approx(246.64)


@pytest.mark.parametrize("annual_demand, holding_cost", [(0, 60), (3650, 0), (-1, 60)])
def test_eoq_is_zero_without_demand_or_holding_cost(annual_demand, holding_cost):
    assert calculate_eoq(annual_demand, 500, holding_cost) == 0


def test_safety_stock_uses_95_percent_z_score_by_default():
    # 1.6449 * 2.0 * sqrt(9) = 9.87
    assert calculate_safety_stock(2.0, 9) == pytest.approx(9.87)


def test_reorder_point_is_lead_time_demand_plus_safety_stock():
    assert calculate_rop(10, 7, 9.87) == pytest.approx(79.87)


def test_demand_metrics_zero_fill_gaps_between_first_and_last_sale(client):
    product_id = make_product(client)
    add_daily_sales(client, product_id, [10, 0, 20])  # the 0 is inserted as a real row
    with connection() as conn:
        avg, std = get_product_demand_metrics(product_id, conn)
    assert avg == pytest.approx(10.0)
    assert std == pytest.approx(10.0)


def test_demand_metrics_need_at_least_two_sales(client):
    product_id = make_product(client)
    add_daily_sales(client, product_id, [10])
    with connection() as conn:
        assert get_product_demand_metrics(product_id, conn) == (0.0, 0.0)
