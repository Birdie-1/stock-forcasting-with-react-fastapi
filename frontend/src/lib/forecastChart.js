// Pure data transforms behind the Forecasting page charts.
import { formatShortDate } from './format';

const DAYS_PER_WEEK = 7;

const toISODate = (date) => {
  const y = date.getFullYear();
  const m = String(date.getMonth() + 1).padStart(2, '0');
  const d = String(date.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
};

/** ISO date of the Monday that starts the week containing `isoDate`. */
export function mondayOf(isoDate) {
  const date = new Date(isoDate);
  const daysSinceMonday = (date.getDay() + 6) % 7;
  date.setDate(date.getDate() - daysSinceMonday);
  return toISODate(date);
}

/** Groups points (each with a `dateISO`) into Monday-start weeks, oldest first. */
function groupByWeek(points) {
  const weeks = new Map();
  for (const point of points) {
    const monday = mondayOf(point.dateISO);
    if (!weeks.has(monday)) weeks.set(monday, []);
    weeks.get(monday).push(point);
  }
  return [...weeks.entries()].sort(([a], [b]) => (a < b ? -1 : 1));
}

/** Scales a partial-week total to a full 7-day week so short weeks don't look like dips. */
const perFullWeek = (total, daysInWeek) => Math.round((total / daysInWeek) * DAYS_PER_WEEK);

const sum = (points, key) => points.reduce((total, point) => total + point[key], 0);

/** Total quantity per sale date, oldest first: [{ dateISO, date, actual }]. */
export function dailySalesSeries(sales) {
  const totals = {};
  for (const sale of sales) {
    totals[sale.sale_date] = (totals[sale.sale_date] || 0) + sale.quantity;
  }
  return Object.keys(totals)
    .sort()
    .map((dateISO) => ({ dateISO, date: formatShortDate(dateISO), actual: totals[dateISO] }));
}

/** Keeps only the last `days` days before the newest point. `days` of 0 keeps everything. */
export function lastNDays(series, days) {
  if (!days || days <= 0 || series.length === 0) return series;
  const start = new Date(series[series.length - 1].dateISO);
  start.setDate(start.getDate() - days);
  return series.filter((point) => new Date(point.dateISO) >= start);
}

/** Actual sales for the chart, filtered to the range and optionally grouped by week. */
export function historySeries(dailySeries, rangeDays, granularity) {
  const inRange = lastNDays(dailySeries, rangeDays);
  if (granularity !== 'weekly') return inRange;

  return groupByWeek(inRange).map(([monday, days]) => ({
    dateISO: monday,
    date: formatShortDate(monday),
    actual: perFullWeek(sum(days, 'actual'), days.length),
    rawActual: sum(days, 'actual'),
    isPartial: days.length < DAYS_PER_WEEK,
  }));
}

/** Forecast points with confidence bounds, daily or grouped by week. Lower bounds never go below 0. */
export function forecastSeries(forecast, granularity) {
  const daily = forecast.dates.map((dateISO, i) => {
    const [lower, upper] = forecast.confidence_intervals[i] || [0, 0];
    return { dateISO, value: forecast.values[i], lower, upper };
  });

  if (granularity !== 'weekly') {
    return daily.map(({ dateISO, value, lower, upper }) => ({
      dateISO,
      date: formatShortDate(dateISO),
      forecast: Math.round(value),
      ci_lower: Math.max(0, Math.round(lower)),
      ci_upper: Math.round(upper),
    }));
  }

  return groupByWeek(daily).map(([monday, days]) => ({
    dateISO: monday,
    date: formatShortDate(monday),
    forecast: perFullWeek(sum(days, 'value'), days.length),
    ci_lower: Math.max(0, perFullWeek(sum(days, 'lower'), days.length)),
    ci_upper: perFullWeek(sum(days, 'upper'), days.length),
    isPartial: days.length < DAYS_PER_WEEK,
  }));
}

/** History followed by forecast, with `ci_range` set for the confidence band. */
export function combineSeries(history, forecastPoints) {
  return [...history, ...forecastPoints].map((point) => ({
    ...point,
    ci_range: [point.ci_lower, point.ci_upper],
  }));
}

const COST_CURVE_POINTS = 20;

/** Holding, ordering and total yearly cost for order quantities from 0.5x to 2x EOQ, plus the EOQ itself. */
export function costCurve(policy, product) {
  const { eoq, annual_demand } = policy;
  if (!eoq || eoq <= 0) return [];
  const holdingCostPerUnit = product.unit_cost * product.holding_cost_percentage;
  const costsAt = (qty) => {
    const holding = (qty / 2) * holdingCostPerUnit;
    const ordering = (annual_demand / qty) * product.ordering_cost;
    return { holding, ordering, total: holding + ordering };
  };

  const startQty = Math.max(1, Math.floor(eoq * 0.5));
  const endQty = Math.ceil(eoq * 2.0);
  const step = Math.max(1, Math.floor((endQty - startQty) / COST_CURVE_POINTS));

  const points = [];
  for (let qty = startQty; qty <= endQty; qty += step) {
    points.push({ qty, ...costsAt(qty) });
  }
  points.push({ qty: Math.round(eoq), ...costsAt(eoq), isEOQ: true });

  return points.sort((a, b) => a.qty - b.qty);
}

const SAWTOOTH_CYCLES = 3;
const SAWTOOTH_MAX_DAYS = 365;

/**
 * Simulates On-hand Stock day by day under the Inventory Policy: consume the
 * average daily demand and order EOQ whenever stock on hand plus stock already
 * on order is at or below the Reorder Point; each order arrives after the lead
 * time. Counting stock on order lets several orders be outstanding at once, which
 * is what keeps the shelf stocked when lead-time demand is larger than EOQ
 * (Reorder Point > EOQ + Safety Stock). An arrival adds a second point on the
 * same day so the line jumps vertically.
 *
 * Starts at EOQ + Safety Stock (just after a delivery), or at the Reorder Point
 * when that is higher, so the first cycle is already in steady state.
 * Returns [] when the policy has no positive EOQ or demand to simulate.
 */
export function sawtoothSeries(policy, product) {
  const { eoq, safety_stock, reorder_point, avg_daily_demand } = policy;
  const { lead_time_days } = product;
  if (!(eoq > 0) || !(avg_daily_demand > 0) || reorder_point == null) return [];

  const cycleLength = eoq / avg_daily_demand;
  const totalDays = Math.min(
    Math.ceil(cycleLength * SAWTOOTH_CYCLES + lead_time_days * SAWTOOTH_CYCLES) + 10,
    SAWTOOTH_MAX_DAYS,
  );

  const points = [];
  const record = (day, stock) => points.push({
    day,
    stock: Math.max(0, stock),
    reorderPoint: reorder_point,
    safetyStock: safety_stock,
  });

  let stock = Math.max(eoq + safety_stock, reorder_point);
  const arrivals = []; // arrival days of outstanding orders, earliest first
  for (let day = 1; day <= totalDays; day++) {
    record(day, stock);

    let arrived = 0;
    while (arrivals.length > 0 && arrivals[0] <= day) {
      arrivals.shift();
      arrived += 1;
    }
    if (arrived > 0) {
      stock += eoq * arrived;
      record(day, stock);
    }
    while (stock + eoq * arrivals.length <= reorder_point) {
      arrivals.push(day + lead_time_days);
    }
    stock -= avg_daily_demand;
  }
  return points;
}
