"""Inventory math and the Inventory Policy (ADR 0001)."""
from datetime import date, timedelta

import numpy as np
import pytest

import inventory
from forecasting import FittedModel, daily_demand, fit_arima
from inventory import (
    calculate_eoq, calculate_rop, calculate_safety_stock, compute_inventory_policy, independent_days_std,
    planning_horizon, whole_units,
)

THROUGH = date(2024, 3, 31)
PRODUCT = {"unit_cost": 100.0, "holding_cost_percentage": 0.2, "ordering_cost": 500.0, "lead_time_days": 7}


def sales_ending(quantities, end=THROUGH):
    start = end - timedelta(days=len(quantities) - 1)
    return [{"sale_date": (start + timedelta(days=i)).isoformat(), "quantity": q} for i, q in enumerate(quantities)]


# --- Formulas -------------------------------------------------------------------

def test_eoq_classic_formula():
    # sqrt(2 * 3650 * 500 / 60) = 246.64
    assert calculate_eoq(3650, 500, 60) == pytest.approx(246.64, abs=0.01)


@pytest.mark.parametrize("annual_demand, holding_cost", [(0, 60), (3650, 0), (-1, 60)])
def test_eoq_is_zero_without_demand_or_holding_cost(annual_demand, holding_cost):
    assert calculate_eoq(annual_demand, 500, holding_cost) == 0


def test_safety_stock_uses_95_percent_z_score_by_default():
    # 1.6449 * 2.0 * sqrt(9) = 9.87
    assert calculate_safety_stock(independent_days_std(2.0, 9)) == pytest.approx(9.87, abs=0.01)


# --- Lead-time spread of a fitted model ---------------------------------------------

def fitted(order, values):
    return FittedModel(order, fit_arima(values, order))


def simulated_lead_time_std(model, lead_time):
    """Spread of total Demand over Forecast days 2 .. L+1, by simulating the model forward."""
    paths = np.asarray(model.result.simulate(nsimulations=lead_time + 1, repetitions=20_000, anchor="end"))
    return paths.reshape(lead_time + 1, -1)[1:].sum(axis=0).std()


def test_lead_time_std_is_sqrt_lead_time_for_white_noise():
    model = fitted((0, 0, 0), 10 + np.random.default_rng(0).normal(size=300))
    assert model.lead_time_std(7) == pytest.approx(model.residual_std * np.sqrt(7))
    assert model.lead_time_std(0) == 0


@pytest.mark.parametrize("order", [(1, 0, 1), (1, 1, 1)])
def test_lead_time_std_matches_simulation_and_exceeds_sqrt_rule(order):
    """Correlated daily errors (AR terms, differencing) make the lead-time total spread wider than sigma * sqrt(L)."""
    rng = np.random.default_rng(1)
    shocks = rng.normal(size=600)
    values = 50 + (shocks.cumsum() if order[1] else np.convolve(shocks, [1, 0.6, 0.3], "same"))
    model = fitted(order, values)
    assert model.lead_time_std(7) == pytest.approx(simulated_lead_time_std(model, 7), rel=0.03)
    assert model.lead_time_std(7) > 1.4 * model.residual_std * np.sqrt(7)


def test_reorder_point_is_lead_time_demand_plus_safety_stock():
    assert calculate_rop(70, 9.87) == pytest.approx(79.87)


@pytest.mark.parametrize("quantity, expected", [(0, 0), (70.2, 71), (70.0000001, 70), (427.2, 428)])
def test_whole_units_round_up(quantity, expected):
    assert whole_units(quantity) == expected


@pytest.mark.parametrize("lead_time, horizon", [(7, 30), (30, 30), (45, 45)])
def test_planning_horizon_is_lead_time_or_30_days(lead_time, horizon):
    assert planning_horizon(lead_time) == horizon


# --- Demand series ----------------------------------------------------------------

def test_daily_demand_zero_fills_gaps_and_runs_to_the_given_day():
    sales = [
        {"sale_date": "2024-03-01", "quantity": 4},
        {"sale_date": "2024-03-01", "quantity": 6},
        {"sale_date": "2024-03-03", "quantity": 5},
        {"sale_date": "2024-03-06", "quantity": 99},  # after `through`: left out
    ]
    series = daily_demand(sales, date(2024, 3, 5))
    assert series.tolist() == [10, 0, 5, 0, 0]
    assert str(series.index[-1].date()) == "2024-03-05"


def test_daily_demand_is_empty_without_sales():
    assert daily_demand([], THROUGH).empty


# --- Inventory Policy ---------------------------------------------------------------

def test_history_basis_below_ten_sales():
    policy = compute_inventory_policy(PRODUCT, sales_ending([10, 20]), THROUGH)
    assert policy.basis == "history"
    assert policy.avg_daily_demand == 15
    # SS = 1.645 * 7.07 * sqrt(7) = 30.77; ROP = 105 + 30.77; EOQ = sqrt(2 * 5475 * 500 / 20) = 523.2
    assert (policy.safety_stock, policy.reorder_point, policy.eoq) == (31, 136, 524)
    assert policy.arima_order is None
    assert policy.last_sale_date == THROUGH.isoformat()


def test_history_basis_counts_days_since_the_last_sale_as_zero_demand():
    sales = sales_ending([10] * 5, end=THROUGH - timedelta(days=5))
    policy = compute_inventory_policy(PRODUCT, sales, THROUGH)
    assert policy.avg_daily_demand == 5  # 50 units over 10 Shop Days


def test_no_policy_below_two_sales():
    policy = compute_inventory_policy(PRODUCT, sales_ending([10]), THROUGH)
    assert policy.basis is None
    assert (policy.reorder_point, policy.safety_stock, policy.eoq) == (None, None, None)


def test_forecast_basis_from_ten_sales():
    pattern = [8, 12, 10, 9, 11, 13, 7]
    policy = compute_inventory_policy(PRODUCT, sales_ending(pattern * 6), THROUGH)
    assert policy.basis == "forecast"
    assert policy.arima_order is not None
    assert policy.planning_horizon_days == 30
    assert all(isinstance(q, int) for q in (policy.reorder_point, policy.safety_stock, policy.eoq))
    # Safety Stock covers the fitted model's error in the lead-time total (ADR 0004).
    model = fitted(policy.arima_order, daily_demand(sales_ending(pattern * 6), THROUGH))
    safety_stock = calculate_safety_stock(model.lead_time_std(7))
    assert policy.safety_stock == whole_units(safety_stock)
    assert policy.reorder_point == whole_units(policy.lead_time_demand + safety_stock)
    assert policy.annual_demand == pytest.approx(policy.avg_daily_demand * 365)
    assert 5 < policy.avg_daily_demand < 15


def test_falls_back_to_history_when_every_arima_fit_fails(monkeypatch):
    monkeypatch.setattr(inventory, "fit_best_arima", lambda series, **kwargs: None)
    policy = compute_inventory_policy(PRODUCT, sales_ending([10] * 12), THROUGH)
    assert policy.basis == "history"
    assert (policy.reorder_point, policy.eoq) == (70, 428)


def test_policy_ignores_how_far_ahead_the_user_looks():
    """The Planning Horizon depends only on the lead time."""
    long_lead = {**PRODUCT, "lead_time_days": 45}
    policy = compute_inventory_policy(long_lead, sales_ending([10, 12]), THROUGH)
    assert policy.planning_horizon_days == 45


# --- Broken fits ----------------------------------------------------------------------

class FakeFit:
    """Stands in for a statsmodels result: a constant forecast with given intervals."""

    def __init__(self, aic, level, interval=(0.0, 20.0)):
        self.aic, self.level, self.interval = aic, level, interval
        self.resid = np.ones(50)

    def get_forecast(self, steps):
        level, interval = self.level, self.interval

        class Prediction:
            predicted_mean = np.full(steps, level, dtype=float)

            @staticmethod
            def conf_int():
                return np.tile(np.array(interval, dtype=float), (steps, 1))

        return Prediction()


def test_grid_search_skips_fits_with_nan_intervals_or_exploding_forecasts(monkeypatch):
    """On x86 the lowest-AIC model for one demo product exploded (ROP 412,852) with NaN intervals."""
    import forecasting

    fits = {
        (1, 1, 1): FakeFit(aic=100, level=10, interval=(np.nan, np.nan)),  # best AIC, NaN intervals
        (2, 1, 1): FakeFit(aic=110, level=10_000),                         # exploding forecast
        (1, 1, 2): FakeFit(aic=120, level=10),                             # usable
    }
    monkeypatch.setattr(forecasting, "fit_arima", lambda values, order: fits.get(order))
    monkeypatch.setattr(forecasting, "_is_stationary", lambda values: False)

    model = forecasting.fit_best_arima(np.full(60, 12.0))
    assert model.order == (1, 1, 2)


def test_no_usable_fit_falls_back_to_history(monkeypatch):
    import forecasting

    monkeypatch.setattr(forecasting, "fit_arima", lambda values, order: FakeFit(aic=1, level=np.inf))
    policy = compute_inventory_policy(PRODUCT, sales_ending([10] * 12), THROUGH)
    assert policy.basis == "history"
    assert policy.reorder_point == 70


def test_preferred_orders_skip_the_grid_search(monkeypatch):
    import numpy as np
    import pandas as pd

    import forecasting

    series = pd.Series(np.tile([8.0, 12, 10, 9, 11, 13, 7], 8))
    fitted = []
    real_fit = forecasting.fit_arima
    monkeypatch.setattr(forecasting, "fit_arima", lambda s, order: fitted.append(order) or real_fit(s, order))

    model = forecasting.fit_best_arima(series, preferred_orders=[(1, 0, 1)])
    assert model.order == (1, 0, 1)
    assert fitted == [(1, 0, 1)]


def test_unusable_preferred_orders_fall_back_to_the_grid_search(monkeypatch):
    import numpy as np
    import pandas as pd

    import forecasting

    series = pd.Series(np.tile([8.0, 12, 10, 9, 11, 13, 7], 8))
    real_fit = forecasting.fit_arima
    monkeypatch.setattr(forecasting, "fit_arima",
                        lambda s, order: None if order == (3, 2, 3) else real_fit(s, order))

    model = forecasting.fit_best_arima(series, preferred_orders=[(3, 2, 3)])
    assert model is not None and model.order != (3, 2, 3)
