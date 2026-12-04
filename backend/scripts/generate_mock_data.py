"""Reset the database and fill it with a neighbourhood minimart's Products, Sales and stock movements.

Run from backend/:  python -m scripts.generate_mock_data

Sales always end yesterday (Bangkok time), so the data never goes stale: re-run
the script, or start the API with SEED_DEMO_DATA=1, and the charts start from today.

Demand follows the real calendar, so the charts line up with what a Thai shop
owner would expect:
- weekends sell more (office drinks such as canned coffee sell less),
- drinks peak in the hot season (March to May, highest in April),
  instant noodles and raincoats in the rainy season (June to October),
- school milk drops during school holidays (April to mid-May, and October),
- instant noodles and canned fish sell more in the last days of the month,
  household goods in the first days after payday,
- Songkran and New Year add a bump for drinks and snacks.
Daily quantities are Poisson draws around that pattern, with some extra spread.

Older Sales are a Sales Backfill (no Stock-outs). The last RECORDED_DAYS are
simulated day by day: each day's Sales are a Stock-out, deliveries arrive as
Stock-ins a lead time after the shop reorders, and On-hand Stock is whatever
that leaves. Transactions, Sales and stock therefore tell the same story.
"""
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone

import numpy as np
import pandas as pd

import db
from shopday import SHOP_TIMEZONE, shop_now

RANDOM_SEED = 42
HISTORY_DAYS = 3 * 365
RECORDED_DAYS = 30            # the most recent days, recorded as Stock-outs
DISPERSION = 25               # Gamma shape behind the Poisson draws: lower = more spread
SALES_NOTE = "ขายหน้าร้าน (สรุปยอดรายวัน)"
DELIVERY_NOTE = "รับสินค้าจากผู้จัดจำหน่าย"
SALES_HOUR = 20               # Bangkok time the day's Stock-out is recorded
DELIVERY_HOUR = 9             # Bangkok time a delivery is received


@dataclass
class MockProduct:
    code: str
    name: str
    category: str
    unit: str
    unit_cost: float
    ordering_cost: float
    holding_cost_percentage: float
    lead_time_days: int
    base_demand: float        # units per day before any calendar effect
    trend: float = 0.0        # growth per year, e.g. 0.1 = +10% a year
    effects: dict = field(default_factory=dict)
    forgot_to_reorder: bool = False  # the demo's cautionary tale: runs out on the last day


# effects (each optional):
#   weekend:   how strongly the shop's weekend pattern applies (1 = fully, 0 = flat)
#   office:    True for drinks bought on the way to work: weekdays up, weekends down
#   hot:       extra demand at the peak of the hot season (0.4 = +40% in mid-April)
#   rainy:     extra demand at the peak of the rainy season
#   school:    demand multiplier during school holidays (0.6 = -40%)
#   month_end: extra demand on the 25th to the last day of the month
#   payday:    extra demand on the 1st to the 5th
#   songkran:  extra demand on 12-16 April
#   new_year:  extra demand from 29 December to 1 January
PRODUCTS = [
    MockProduct("DRK001", "น้ำดื่ม 600 มล.", "เครื่องดื่ม", "ขวด", 4.5, 120, 0.25, 2, 70, 0.05,
                {"weekend": 0.6, "hot": 0.45, "songkran": 0.6, "new_year": 0.2}),
    MockProduct("DRK002", "น้ำอัดลม รสโคล่า 325 มล.", "เครื่องดื่ม", "กระป๋อง", 11, 150, 0.20, 3, 28, 0.02,
                {"weekend": 1.0, "hot": 0.35, "songkran": 0.4, "new_year": 0.5}),
    MockProduct("DRK003", "ชาเขียวพร้อมดื่ม 500 มล.", "เครื่องดื่ม", "ขวด", 14, 150, 0.20, 3, 24, 0.12,
                {"weekend": 0.7, "hot": 0.30, "songkran": 0.3}),
    MockProduct("DRK004", "กาแฟกระป๋อง 180 มล.", "เครื่องดื่ม", "กระป๋อง", 10.5, 150, 0.20, 4, 22, 0.04,
                {"office": True, "hot": 0.10}),
    MockProduct("DRK005", "นม UHT รสจืด 225 มล.", "เครื่องดื่ม", "กล่อง", 8.5, 150, 0.25, 3, 20, 0.0,
                {"office": True, "school": 0.6}),
    MockProduct("SNK001", "มันฝรั่งทอดกรอบ 48 ก.", "ขนมขบเคี้ยว", "ถุง", 17, 200, 0.20, 5, 14, 0.06,
                {"weekend": 1.2, "new_year": 0.6, "songkran": 0.2}),
    MockProduct("FOD001", "บะหมี่กึ่งสำเร็จรูป รสต้มยำกุ้ง", "อาหารแห้ง", "ซอง", 5.2, 200, 0.18, 5, 50, 0.03,
                {"weekend": 0.4, "rainy": 0.20, "month_end": 0.30}),
    MockProduct("FOD002", "ปลากระป๋องในซอสมะเขือเทศ 155 ก.", "อาหารแห้ง", "กระป๋อง", 14, 200, 0.18, 7, 9, 0.02,
                {"rainy": 0.10, "month_end": 0.30}),
    MockProduct("FOD003", "ข้าวหอมมะลิ 5 กก.", "อาหารแห้ง", "ถุง", 170, 300, 0.15, 7, 3.5, 0.0,
                {"payday": 0.40}, forgot_to_reorder=True),
    MockProduct("PER001", "ยาสีฟัน 150 ก.", "ของใช้ส่วนตัว", "หลอด", 42, 250, 0.20, 10, 4.5, 0.03,
                {"payday": 0.30}),
    MockProduct("PER002", "แชมพู 170 มล.", "ของใช้ส่วนตัว", "ขวด", 62, 250, 0.20, 10, 3.5, 0.05,
                {"payday": 0.30, "hot": 0.10}),
    MockProduct("PER003", "สบู่ก้อน 70 ก.", "ของใช้ส่วนตัว", "ก้อน", 11, 250, 0.20, 10, 9, 0.0,
                {"payday": 0.25, "hot": 0.20}),
    MockProduct("HOM001", "กระดาษทิชชู่ แพ็ค 6 ม้วน", "ของใช้ในบ้าน", "แพ็ค", 52, 250, 0.25, 7, 6, 0.04,
                {"payday": 0.30, "weekend": 0.3}),
    MockProduct("HOM002", "ผงซักฟอก 800 ก.", "ของใช้ในบ้าน", "ถุง", 48, 250, 0.20, 7, 5, 0.02,
                {"payday": 0.30, "rainy": 0.10}),
    MockProduct("SEA001", "เสื้อกันฝนแบบพกพา", "ของใช้ตามฤดูกาล", "ตัว", 30, 200, 0.25, 14, 0.4, 0.03,
                {"rainy": 7.0, "weekend": 0.3}),
]

# Mon .. Sun. A neighbourhood shop sells most on Friday evening and the weekend.
WEEKEND_PATTERN = np.array([1.0, 0.95, 0.95, 1.0, 1.1, 1.25, 1.15])
OFFICE_PATTERN = np.array([1.1, 1.1, 1.1, 1.1, 1.05, 0.75, 0.7])
HOT_PEAK_DAY, HOT_WIDTH = 105, 35        # mid-April
RAINY_PEAK_DAY, RAINY_WIDTH = 230, 55    # mid-August


def _seasonal_bump(day_of_year: np.ndarray, peak: int, width: int) -> np.ndarray:
    """1 at the peak day, falling smoothly to 0, wrapping around the year end."""
    distance = np.abs(day_of_year - peak)
    distance = np.minimum(distance, 365 - distance)
    return np.exp(-((distance / width) ** 2))


def _school_holiday(days: pd.DatetimeIndex) -> np.ndarray:
    """April to 15 May, and October: the Thai school holidays."""
    month, day = days.month.to_numpy(), days.day.to_numpy()
    return (month == 4) | ((month == 5) & (day <= 15)) | (month == 10)


def calendar_multiplier(product: MockProduct, days: pd.DatetimeIndex) -> np.ndarray:
    """How much the calendar scales a Product's base Demand on each day."""
    e = product.effects
    weekday = days.weekday.to_numpy()
    month, day = days.month.to_numpy(), days.day.to_numpy()
    doy = days.dayofyear.to_numpy()

    if e.get("office"):
        m = OFFICE_PATTERN[weekday].copy()
    else:
        m = 1 + e.get("weekend", 0.0) * (WEEKEND_PATTERN[weekday] - 1)

    m *= 1 + e.get("hot", 0.0) * _seasonal_bump(doy, HOT_PEAK_DAY, HOT_WIDTH)
    m *= 1 + e.get("rainy", 0.0) * _seasonal_bump(doy, RAINY_PEAK_DAY, RAINY_WIDTH)
    if "school" in e:
        m *= np.where(_school_holiday(days), e["school"], 1.0)
    m *= 1 + e.get("month_end", 0.0) * (day >= 25)
    m *= 1 + e.get("payday", 0.0) * (day <= 5)
    m *= 1 + e.get("songkran", 0.0) * ((month == 4) & (day >= 12) & (day <= 16))
    m *= 1 + e.get("new_year", 0.0) * (((month == 12) & (day >= 29)) | ((month == 1) & (day == 1)))
    return m


def expected_demand(product: MockProduct, days: pd.DatetimeIndex) -> np.ndarray:
    years = np.arange(len(days)) / 365
    return product.base_demand * (1 + product.trend * years) * calendar_multiplier(product, days)


def expected_demand_by_code(end: date) -> dict[str, pd.Series]:
    """The noise-free Demand pattern each Product's Sales are drawn around, for the seed ending on `end`.

    The backtest uses it as the best possible forecast: whatever error is left is pure noise.
    """
    days = pd.date_range(end - timedelta(days=HISTORY_DAYS - 1), end, freq="D")
    return {product.code: pd.Series(expected_demand(product, days), index=days) for product in PRODUCTS}


def simulate_demand(product: MockProduct, days: pd.DatetimeIndex, rng: np.random.Generator) -> np.ndarray:
    """Daily quantities: Poisson around the expected Demand, with Gamma-distributed extra spread."""
    expected = expected_demand(product, days)
    spread = rng.gamma(DISPERSION, 1 / DISPERSION, len(days))
    return rng.poisson(expected * spread)


def _reorder_rule(product: MockProduct, recent: np.ndarray) -> tuple[float, int]:
    """The shop's own rule of thumb (not the app's policy): reorder point and order size."""
    mean, std = float(recent.mean()), float(recent.std())
    lead = product.lead_time_days
    reorder_point = mean * lead + 1.65 * std * np.sqrt(lead)
    holding = product.unit_cost * product.holding_cost_percentage
    order_size = max(1, round(np.sqrt(2 * mean * 365 * product.ordering_cost / holding)))
    return reorder_point, order_size


@dataclass
class StockRun:
    sales: np.ndarray          # quantities actually sold (capped by stock)
    stock_outs: list           # (day index, quantity)
    deliveries: list           # (day index, quantity)
    final_stock: int


def simulate_stock(product: MockProduct, demand: np.ndarray, rng: np.random.Generator) -> StockRun:
    """Run the last RECORDED_DAYS: sell, receive deliveries, reorder at the rule-of-thumb point.

    A day's Sales can't exceed what is on the shelf; the rest is lost, as in a real shop.
    A Product the owner forgot to reorder starts with exactly enough for the window
    and sells its last unit yesterday, so it shows up as Out of Stock.
    """
    start = len(demand) - RECORDED_DAYS
    reorder_point, order_size = _reorder_rule(product, demand[max(0, start - 60):start])
    if product.forgot_to_reorder:
        reorder_point, stock = -1, int(demand[start:].sum())
    else:
        stock = round(reorder_point + order_size * rng.uniform(0.2, 1.0))
    arrivals: dict[int, int] = {}
    sales = demand.copy()
    stock_outs, deliveries = [], []

    for i in range(start, len(demand)):
        if i in arrivals:
            received = arrivals.pop(i)
            stock += received
            deliveries.append((i, received))
        sold = min(int(demand[i]), stock)
        sales[i] = sold
        stock -= sold
        if sold:
            stock_outs.append((i, sold))
        on_order = sum(arrivals.values())
        if stock + on_order <= reorder_point:
            arrivals[i + product.lead_time_days] = order_size

    return StockRun(sales, stock_outs, deliveries, stock)


def _utc(day: date, hour: int) -> str:
    local = datetime.combine(day, time(hour), tzinfo=SHOP_TIMEZONE)
    return local.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def reset_database():
    """Drop every table and recreate the schema. Returns an open connection."""
    conn = db.connect()
    conn.executescript("""
        DROP TABLE IF EXISTS policy_forecasts;
        DROP TABLE IF EXISTS inventory_policies;
        DROP TABLE IF EXISTS transactions;
        DROP TABLE IF EXISTS sales_history;
        DROP TABLE IF EXISTS products;
    """)
    db.init_db(conn)
    return conn


def populate(conn, end: date | None = None) -> None:
    """Fill an empty schema with the minimart's Products, Sales and recent stock movements.

    Sales end on `end` (default: yesterday). Seeded, so the same `end` always
    produces the same data.
    """
    rng = np.random.default_rng(RANDOM_SEED)
    end = end or shop_now().date() - timedelta(days=1)
    days = pd.date_range(end - timedelta(days=HISTORY_DAYS - 1), end, freq="D")

    for product in PRODUCTS:
        demand = simulate_demand(product, days, rng)
        run = simulate_stock(product, demand, rng)

        cursor = conn.execute(
            """
            INSERT INTO products (code, name, category, unit, unit_cost, ordering_cost,
                                  holding_cost_percentage, lead_time_days, current_stock)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (product.code, product.name, product.category, product.unit, product.unit_cost,
             product.ordering_cost, product.holding_cost_percentage, product.lead_time_days,
             run.final_stock),
        )
        product_id = cursor.lastrowid

        conn.executemany(
            "INSERT INTO sales_history (product_id, sale_date, quantity) VALUES (?, ?, ?)",
            [(product_id, day.date().isoformat(), int(q)) for day, q in zip(days, run.sales) if q > 0],
        )
        movements = [(i, "out", q, SALES_HOUR, SALES_NOTE) for i, q in run.stock_outs]
        movements += [(i, "in", q, DELIVERY_HOUR, DELIVERY_NOTE) for i, q in run.deliveries]
        conn.executemany(
            """
            INSERT INTO transactions (product_id, transaction_type, quantity, transaction_date, note)
            VALUES (?, ?, ?, ?, ?)
            """,
            [(product_id, kind, int(q), _utc(days[i].date(), hour), note)
             for i, kind, q, hour, note in movements],
        )
    conn.commit()


def seed_if_empty() -> bool:
    """Populate the database when it has no Products. Returns True if it seeded.

    Used by the API at startup when SEED_DEMO_DATA=1 (the hosted demo), so a fresh
    container always comes up with data that ends yesterday.
    """
    with db.connection() as conn:
        db.init_db(conn)
        if conn.execute("SELECT COUNT(*) FROM products").fetchone()[0] > 0:
            return False
        populate(conn)
        return True


def main():
    print("Initializing database...")
    conn = reset_database()
    try:
        populate(conn)
        print(f"Mock data written to {db.database_path()}")
        for label, table in [("Products", "products"), ("Sales records", "sales_history"),
                             ("Transactions", "transactions")]:
            count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            print(f"  {label}: {count}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
