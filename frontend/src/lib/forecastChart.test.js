import { describe, expect, it } from 'vitest';
import {
  combineSeries,
  costCurve,
  dailySalesSeries,
  forecastSeries,
  historySeries,
  lastNDays,
  mondayOf,
  sawtoothSeries,
} from './forecastChart';

// 2024-01-01 was a Monday.
const days = (startISO, values) =>
  values.map((actual, i) => {
    const d = new Date(startISO);
    d.setDate(d.getDate() + i);
    return { dateISO: d.toISOString().slice(0, 10), actual };
  });

describe('mondayOf', () => {
  it('maps every day of a week to its Monday', () => {
    expect(mondayOf('2024-01-01')).toBe('2024-01-01');
    expect(mondayOf('2024-01-03')).toBe('2024-01-01');
    expect(mondayOf('2024-01-07')).toBe('2024-01-01'); // Sunday belongs to the week before
    expect(mondayOf('2024-01-08')).toBe('2024-01-08');
  });
});

describe('dailySalesSeries', () => {
  it('totals sales per date and sorts oldest first', () => {
    const series = dailySalesSeries([
      { sale_date: '2024-01-02', quantity: 5 },
      { sale_date: '2024-01-01', quantity: 3 },
      { sale_date: '2024-01-02', quantity: 2 },
    ]);
    expect(series.map(({ dateISO, actual }) => [dateISO, actual])).toEqual([
      ['2024-01-01', 3],
      ['2024-01-02', 7],
    ]);
    expect(series[0].date).toBeTypeOf('string');
  });
});

describe('lastNDays', () => {
  const series = days('2024-01-01', [1, 1, 1, 1, 1, 1, 1, 1, 1, 1]); // Jan 1..10

  it('keeps points on or after newest minus N days', () => {
    expect(lastNDays(series, 3).map((p) => p.dateISO)).toEqual(['2024-01-07', '2024-01-08', '2024-01-09', '2024-01-10']);
  });

  it('keeps everything when N is 0', () => {
    expect(lastNDays(series, 0)).toBe(series);
  });
});

describe('historySeries', () => {
  it('passes daily points through when granularity is daily', () => {
    const series = days('2024-01-01', [4, 5]);
    expect(historySeries(series, 0, 'daily')).toEqual(series);
  });

  it('sums full weeks and scales partial weeks up to 7 days', () => {
    // Full week Jan 1-7 (7 x 10) then 2 days of Jan 8 week (10 + 20).
    const series = days('2024-01-01', [10, 10, 10, 10, 10, 10, 10, 10, 20]);
    const weekly = historySeries(series, 0, 'weekly');
    expect(weekly.map(({ dateISO, actual, rawActual, isPartial }) => ({ dateISO, actual, rawActual, isPartial }))).toEqual([
      { dateISO: '2024-01-01', actual: 70, rawActual: 70, isPartial: false },
      { dateISO: '2024-01-08', actual: 105, rawActual: 30, isPartial: true },
    ]);
  });
});

describe('forecastSeries', () => {
  const forecast = {
    dates: ['2024-01-06', '2024-01-07', '2024-01-08'],
    values: [10.4, 12.6, 8],
    confidence_intervals: [[-3, 20], [2.4, 22.5], [1, 15]],
  };

  it('rounds daily values and clamps the lower bound at 0', () => {
    expect(forecastSeries(forecast, 'daily').map(({ forecast: f, ci_lower, ci_upper }) => [f, ci_lower, ci_upper])).toEqual([
      [10, 0, 20],
      [13, 2, 23],
      [8, 1, 15],
    ]);
  });

  it('groups by week and scales partial weeks to 7 days', () => {
    const weekly = forecastSeries(forecast, 'weekly');
    expect(weekly.map(({ dateISO, forecast: f, ci_lower, ci_upper, isPartial }) => ({ dateISO, f, ci_lower, ci_upper, isPartial }))).toEqual([
      // Jan 6-7: total 23 over 2 days -> 80.5 -> 81; lower (-0.6 * 3.5) clamps to 0
      { dateISO: '2024-01-01', f: 81, ci_lower: 0, ci_upper: 149, isPartial: true },
      { dateISO: '2024-01-08', f: 56, ci_lower: 7, ci_upper: 105, isPartial: true },
    ]);
  });

  it('treats a missing confidence interval as [0, 0]', () => {
    const [point] = forecastSeries({ dates: ['2024-01-01'], values: [5], confidence_intervals: [] }, 'daily');
    expect([point.ci_lower, point.ci_upper]).toEqual([0, 0]);
  });
});

describe('combineSeries', () => {
  it('appends forecast after history and adds the confidence band range', () => {
    const combined = combineSeries([{ dateISO: 'a', actual: 1 }], [{ dateISO: 'b', forecast: 2, ci_lower: 1, ci_upper: 3 }]);
    expect(combined.map((p) => p.ci_range)).toEqual([[undefined, undefined], [1, 3]]);
  });
});

describe('costCurve', () => {
  const metrics = { eoq: 100, annual_demand: 1000 };
  const product = { unit_cost: 50, holding_cost_percentage: 0.2, ordering_cost: 50 };

  it('spans 0.5x to (at most) 2x EOQ, sorted, and includes the EOQ point', () => {
    const points = costCurve(metrics, product);
    expect(points[0].qty).toBe(50);
    expect(points.at(-1).qty).toBe(197); // step of floor(150 / 20) = 7 stops short of 200
    expect(points.map((p) => p.qty)).toEqual([...points.map((p) => p.qty)].sort((a, b) => a - b));
    const eoqPoint = points.find((p) => p.isEOQ);
    expect(eoqPoint).toMatchObject({ qty: 100, holding: 500, ordering: 500, total: 1000 });
  });

  it('is empty without an EOQ', () => {
    expect(costCurve({ eoq: null, annual_demand: 0 }, product)).toEqual([]);
  });

  it('has its lowest total cost at the EOQ', () => {
    const points = costCurve(metrics, product);
    const cheapest = points.reduce((min, p) => (p.total < min.total ? p : min));
    expect(cheapest.qty).toBe(100);
  });
});

describe('sawtoothSeries', () => {
  const metrics = { eoq: 100, safety_stock: 20, reorder_point: 50, avg_daily_demand: 10 };
  const product = { lead_time_days: 2 };

  it('starts at EOQ + Safety Stock and drains by the daily demand', () => {
    const points = sawtoothSeries(metrics, product);
    expect(points.slice(0, 3).map((p) => p.stock)).toEqual([120, 110, 100]);
    expect(points[0]).toMatchObject({ day: 1, reorderPoint: 50, safetyStock: 20 });
  });

  it('orders at the Reorder Point and jumps by EOQ on the arrival day', () => {
    const points = sawtoothSeries(metrics, product);
    // Stock hits 50 on day 8 -> arrives day 10, when stock is 30 before the delivery.
    const day10 = points.filter((p) => p.day === 10).map((p) => p.stock);
    expect(day10).toEqual([30, 130]);
  });

  it('caps the simulation at 365 days', () => {
    const points = sawtoothSeries({ ...metrics, avg_daily_demand: 0.01 }, product);
    expect(points.at(-1).day).toBe(365);
  });

  it('keeps refilling when the Reorder Point is above EOQ + Safety Stock', () => {
    // Lead-time demand (14 days x 10 = 140) exceeds EOQ (100): two orders are out at once.
    const policy = { eoq: 100, safety_stock: 20, reorder_point: 160, avg_daily_demand: 10 };
    const points = sawtoothSeries(policy, { lead_time_days: 14 });
    const afterFirstDelivery = points.filter((p) => p.day >= 15);
    expect(Math.min(...afterFirstDelivery.map((p) => p.stock))).toBeGreaterThanOrEqual(20); // never below Safety Stock
    const deliveries = points.filter((p, i) => i > 0 && p.day === points[i - 1].day);
    expect(deliveries.length).toBeGreaterThanOrEqual(5);
    expect(points[0].stock).toBe(160); // starts at the Reorder Point, the higher of the two
  });

  it('is empty without a positive EOQ, demand, or Reorder Point', () => {
    expect(sawtoothSeries({ ...metrics, eoq: 0 }, product)).toEqual([]);
    expect(sawtoothSeries({ ...metrics, avg_daily_demand: 0 }, product)).toEqual([]);
    expect(sawtoothSeries({ ...metrics, reorder_point: null }, product)).toEqual([]);
  });
});
