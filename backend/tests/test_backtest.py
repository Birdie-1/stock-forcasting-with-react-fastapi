from datetime import date

import numpy as np
import pandas as pd
import pytest

from backtest import (
    ARIMA, HISTORY_MEAN, MOVING_AVERAGE, NAIVE, SEASONAL_NAIVE,
    ArimaForecast, Fold, backtest_series, baseline_forecasts, bias, fold_origins, interval_coverage,
    lead_time_error, reorder_point, summarize, target_offsets, wape,
)
from scripts.backtest import render_report


def daily(values, start="2024-01-01"):
    return pd.Series(np.asarray(values, dtype=float), index=pd.date_range(start, periods=len(values), freq="D"))


def test_forecast_days_skip_today_like_the_app():
    assert target_offsets(3).tolist() == [2, 3, 4]


def test_baselines_cover_the_same_days_as_the_forecast():
    history = np.arange(1, 29, dtype=float)  # 1..28, the last day is 28
    forecasts = baseline_forecasts(history, horizon=9)

    assert forecasts[NAIVE].tolist() == [28] * 9
    assert forecasts[MOVING_AVERAGE].tolist() == [14.5] * 9
    assert forecasts[HISTORY_MEAN].tolist() == [14.5] * 9
    # Targets are days 30..38 (28 + 2 ..). Each repeats the same weekday's value from the history:
    # day 30 -> 23, ..., day 35 -> 28, day 36 -> 22 (two weeks back, since day 29 isn't known).
    assert forecasts[SEASONAL_NAIVE].tolist() == [23, 24, 25, 26, 27, 28, 22, 23, 24]


def test_seasonal_naive_is_exact_on_a_pure_weekly_pattern():
    week = [5, 5, 5, 5, 5, 9, 9]
    history = np.array(week * 6, dtype=float)
    future = np.array((week * 10)[len(history) + 1:len(history) + 1 + 14], dtype=float)
    assert baseline_forecasts(history, 14)[SEASONAL_NAIVE].tolist() == future.tolist()


def test_fold_origins_leave_room_for_the_horizon():
    origins = fold_origins(date(2024, 6, 30), folds=3, horizon=30, step=30)
    assert origins == [date(2024, 5, 30), date(2024, 4, 30), date(2024, 3, 31)]


def test_wape_and_bias():
    actual = np.array([10, 0, 30])
    forecast = np.array([20, 5, 20])
    assert wape(forecast, actual) == pytest.approx(25 / 40)
    assert bias(forecast, actual) == pytest.approx(5 / 40)
    assert np.isnan(wape(forecast, np.zeros(3)))


def test_lead_time_error_uses_only_the_lead_time():
    actual = np.array([10, 10, 10, 100])
    forecast = np.array([12, 12, 12, 0])
    assert lead_time_error(forecast, actual, lead_time_days=3) == pytest.approx(6 / 30)


def test_interval_coverage():
    intervals = np.array([[0, 10], [0, 10], [5, 6], [0, 1]])
    assert interval_coverage(intervals, np.array([5, 10, 7, 0])) == pytest.approx(0.75)


def fake_arima(value, lead_time_std=None):
    def forecaster(history, horizon, lead_time_days):
        return ArimaForecast(np.full(horizon, value), np.tile([value - 5, value + 5], (horizon, 1)), (1, 0, 1),
                             lead_time_std)
    return forecaster


def test_backtest_series_builds_folds_from_history_before_each_origin():
    series = daily([10] * 100)
    origins = fold_origins(series.index[-1].date(), folds=2, horizon=10, step=10)
    seen = []

    def forecaster(history, horizon, lead_time_days):
        seen.append(history.index[-1].date())
        return fake_arima(10)(history, horizon, lead_time_days)

    folds = backtest_series("P1", series, 7, origins, horizon=10, forecaster=forecaster)

    assert [f.origin for f in folds] == origins
    assert seen == origins  # never sees the days it is scored on
    assert all(len(f.actual) == 10 and f.actual.tolist() == [10] * 10 for f in folds)
    assert folds[0].arima_order == (1, 0, 1)


def test_backtest_series_skips_folds_without_enough_data_or_a_usable_fit():
    series = daily([10] * 60)
    last = series.index[-1].date()
    too_early = date(2024, 1, 10)  # fewer than 28 days of history
    folds = backtest_series("P1", series, 7, [too_early, *fold_origins(last, folds=1, horizon=10)],
                            horizon=10, forecaster=fake_arima(10))
    assert len(folds) == 1

    assert backtest_series("P1", series, 7, fold_origins(last, folds=1, horizon=10),
                           horizon=10, forecaster=lambda history, horizon, lead_time_days: None) == []


def test_summary_ranks_methods_and_reports_coverage():
    # Weekly pattern: seasonal naive is perfect, a flat ARIMA of 6 is not.
    series = daily([5, 5, 5, 5, 5, 9, 9] * 20)
    origins = fold_origins(series.index[-1].date(), folds=3, horizon=14, step=14)
    folds = backtest_series("P1", series, 7, origins, horizon=14, forecaster=fake_arima(6))
    summary = summarize(folds)

    assert summary.folds == 3 and summary.products == 1
    assert summary.scores[0].method == SEASONAL_NAIVE
    assert summary.scores[0].wape == 0
    seasonal = next(s for s in summary.scores if s.method == SEASONAL_NAIVE)
    assert seasonal.wins_vs_arima == 3
    assert summary.arima_interval_coverage == 1.0  # every day is within 6 ± 5
    assert summary.per_product[0]["best_baseline"] == SEASONAL_NAIVE

    report = render_report(summary, "test data", horizon=14, folds_per_product=3)
    assert "| Seasonal naive (same weekday last week) | 0.0% |" in report
    assert ARIMA not in {row["best_baseline"] for row in summary.per_product}


def test_reorder_point_uses_the_apps_formula():
    forecast = ArimaForecast(np.full(10, 10.0), None, (1, 0, 1), lead_time_std=6.0)
    # lead-time Demand 70 + Safety Stock 1.645 * 6 = 79.87, rounded up
    assert reorder_point(forecast, 7) == 80
    assert reorder_point(ArimaForecast(np.full(10, 10.0), None, (1, 0, 1)), 7) is None


def fold(actual, lead_time_days, rop):
    return Fold("P1", date(2024, 1, 1), lead_time_days, np.asarray(actual, dtype=float), {},
                arima_reorder_point=rop)


def test_reorder_point_coverage_compares_lead_time_demand_only():
    assert fold([10, 10, 10, 100], 3, rop=30).reorder_point_covered() is True
    assert fold([10, 10, 11, 0], 3, rop=30).reorder_point_covered() is False
    assert fold([10] * 4, 3, rop=None).reorder_point_covered() is None
    assert fold([10] * 4, 0, rop=30).reorder_point_covered() is None
    assert fold([10] * 4, 5, rop=30).reorder_point_covered() is None  # lead time longer than the fold


def test_summary_reports_reorder_point_service_level():
    # Demand of 10 a day over a 7-day lead time = 70. A flat Forecast of 10 with lead-time std 6 sets
    # ROP 80 (covers it); one of 8 with std 0 sets ROP 56 (doesn't).
    series = daily([10] * 120)
    origins = fold_origins(series.index[-1].date(), folds=2, horizon=10, step=10)
    folds = (backtest_series("P1", series, 7, origins[:1], horizon=10, forecaster=fake_arima(10, 6.0))
             + backtest_series("P2", series, 7, origins[1:], horizon=10, forecaster=fake_arima(8, 0.0)))
    summary = summarize(folds)

    assert (summary.reorder_point_folds, summary.reorder_point_service_level) == (2, 0.5)
    assert [row["reorder_point_covered"] for row in summary.per_product] == [(1, 1), (0, 1)]
    report = render_report(summary, "test data", horizon=10, folds_per_product=1)
    assert "covered the actual lead-time Demand in **50.0%** of 2 folds" in report
