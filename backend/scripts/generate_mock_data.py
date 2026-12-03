"""Reset the database and fill it with mock Products, Sales and transactions.

Run from backend/:  python -m scripts.generate_mock_data

Sales always end yesterday (Bangkok time), so the data never goes stale: re-run
the script, or start the API with SEED_DEMO_DATA=1, and the charts start from today.
"""
import random
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import numpy as np

import db

SHOP_TIMEZONE = ZoneInfo("Asia/Bangkok")
RANDOM_SEED = 42


def shop_now() -> datetime:
    """The current time in the shop's timezone, as a naive datetime."""
    return datetime.now(SHOP_TIMEZONE).replace(tzinfo=None)


def reset_database():
    """Drop every table and recreate the schema. Returns an open connection."""
    conn = db.connect()
    conn.executescript("""
        DROP TABLE IF EXISTS transactions;
        DROP TABLE IF EXISTS sales_history;
        DROP TABLE IF EXISTS products;
    """)
    db.init_db(conn)
    return conn


def generate_seasonal_pattern(base_demand, num_days, trend=0.0, seasonality_strength=0.3):
    """Generate sales with trend and seasonality"""
    days = np.arange(num_days)
    
    # Trend component
    trend_component = base_demand + (trend * days / 365)
    
    # Seasonal component (yearly cycle)
    seasonal_component = seasonality_strength * base_demand * np.sin(2 * np.pi * days / 365)
    
    # Weekly pattern (weekends vs weekdays)
    weekly_pattern = np.array([1.2 if i % 7 in [5, 6] else 1.0 for i in range(num_days)])
    
    # Random noise
    noise = np.random.normal(0, base_demand * 0.15, num_days)
    
    # Combine components
    sales = (trend_component + seasonal_component) * weekly_pattern + noise
    sales = np.maximum(sales, 0)  # No negative sales
    
    return np.round(sales).astype(int)

def initial_stock(product):
    """On-hand Stock worth 0.8x-3.5x of demand over the Lead Time.

    Roughly a third of products land at or below their Reorder Point, so the
    dashboard shows a mix of healthy and reorder items instead of all red.
    """
    lead_time_demand = product['base_demand'] * product['lead_time_days']
    return round(lead_time_demand * random.uniform(0.8, 3.5))


def insert_products(conn):
    """Insert alcohol products"""
    products = [
        # Whiskey
        {
            'code': 'WHI001',
            'name': 'Johnnie Walker Black Label 750ml',
            'category': 'Whiskey',
            'unit': 'ขวด',
            'unit_cost': 1200.0,
            'ordering_cost': 800.0,
            'holding_cost_percentage': 0.20,
            'lead_time_days': 14,
            'base_demand': 25,
            'trend': 2.0,
            'seasonality': 0.4
        },
        {
            'code': 'WHI002',
            'name': 'Chivas Regal 12 Years 700ml',
            'category': 'Whiskey',
            'unit': 'ขวด',
            'unit_cost': 1500.0,
            'ordering_cost': 800.0,
            'holding_cost_percentage': 0.20,
            'lead_time_days': 14,
            'base_demand': 18,
            'trend': 1.0,
            'seasonality': 0.3
        },
        {
            'code': 'WHI003',
            'name': 'Jack Daniels 750ml',
            'category': 'Whiskey',
            'unit': 'ขวด',
            'unit_cost': 1100.0,
            'ordering_cost': 800.0,
            'holding_cost_percentage': 0.20,
            'lead_time_days': 10,
            'base_demand': 30,
            'trend': 3.0,
            'seasonality': 0.35
        },
        # Vodka
        {
            'code': 'VOD001',
            'name': 'Absolut Vodka 750ml',
            'category': 'Vodka',
            'unit': 'ขวด',
            'unit_cost': 800.0,
            'ordering_cost': 600.0,
            'holding_cost_percentage': 0.18,
            'lead_time_days': 10,
            'base_demand': 35,
            'trend': 1.5,
            'seasonality': 0.25
        },
        {
            'code': 'VOD002',
            'name': 'Smirnoff Red 750ml',
            'category': 'Vodka',
            'unit': 'ขวด',
            'unit_cost': 600.0,
            'ordering_cost': 500.0,
            'holding_cost_percentage': 0.18,
            'lead_time_days': 7,
            'base_demand': 45,
            'trend': 2.0,
            'seasonality': 0.2
        },
        # Rum
        {
            'code': 'RUM001',
            'name': 'Bacardi Superior 750ml',
            'category': 'Rum',
            'unit': 'ขวด',
            'unit_cost': 700.0,
            'ordering_cost': 600.0,
            'holding_cost_percentage': 0.18,
            'lead_time_days': 10,
            'base_demand': 28,
            'trend': 1.0,
            'seasonality': 0.4
        },
        {
            'code': 'RUM002',
            'name': 'Captain Morgan Spiced 750ml',
            'category': 'Rum',
            'unit': 'ขวด',
            'unit_cost': 750.0,
            'ordering_cost': 600.0,
            'holding_cost_percentage': 0.18,
            'lead_time_days': 12,
            'base_demand': 22,
            'trend': 0.5,
            'seasonality': 0.3
        },
        # Beer
        {
            'code': 'BEE001',
            'name': 'Heineken 330ml (ลัง 24 ขวด)',
            'category': 'Beer',
            'unit': 'ลัง',
            'unit_cost': 450.0,
            'ordering_cost': 400.0,
            'holding_cost_percentage': 0.15,
            'lead_time_days': 5,
            'base_demand': 80,
            'trend': 5.0,
            'seasonality': 0.5
        },
        {
            'code': 'BEE002',
            'name': 'Singha 330ml (ลัง 24 ขวด)',
            'category': 'Beer',
            'unit': 'ลัง',
            'unit_cost': 400.0,
            'ordering_cost': 400.0,
            'holding_cost_percentage': 0.15,
            'lead_time_days': 3,
            'base_demand': 100,
            'trend': 8.0,
            'seasonality': 0.45
        },
        {
            'code': 'BEE003',
            'name': 'Chang 320ml (ลัง 24 ขวด)',
            'category': 'Beer',
            'unit': 'ลัง',
            'unit_cost': 380.0,
            'ordering_cost': 400.0,
            'holding_cost_percentage': 0.15,
            'lead_time_days': 3,
            'base_demand': 90,
            'trend': 6.0,
            'seasonality': 0.4
        },
        # Wine
        {
            'code': 'WIN001',
            'name': 'Yellow Tail Shiraz 750ml',
            'category': 'Wine',
            'unit': 'ขวด',
            'unit_cost': 350.0,
            'ordering_cost': 500.0,
            'holding_cost_percentage': 0.20,
            'lead_time_days': 15,
            'base_demand': 15,
            'trend': 1.5,
            'seasonality': 0.35
        },
        {
            'code': 'WIN002',
            'name': 'Casillero del Diablo Cabernet 750ml',
            'category': 'Wine',
            'unit': 'ขวด',
            'unit_cost': 500.0,
            'ordering_cost': 500.0,
            'holding_cost_percentage': 0.20,
            'lead_time_days': 15,
            'base_demand': 12,
            'trend': 0.8,
            'seasonality': 0.3
        },
        # Liqueur
        {
            'code': 'LIQ001',
            'name': 'Baileys Irish Cream 750ml',
            'category': 'Liqueur',
            'unit': 'ขวด',
            'unit_cost': 900.0,
            'ordering_cost': 600.0,
            'holding_cost_percentage': 0.20,
            'lead_time_days': 12,
            'base_demand': 20,
            'trend': 1.0,
            'seasonality': 0.5
        },
        {
            'code': 'LIQ002',
            'name': 'Jägermeister 700ml',
            'category': 'Liqueur',
            'unit': 'ขวด',
            'unit_cost': 950.0,
            'ordering_cost': 600.0,
            'holding_cost_percentage': 0.20,
            'lead_time_days': 12,
            'base_demand': 16,
            'trend': 0.5,
            'seasonality': 0.3
        },
        # Gin
        {
            'code': 'GIN001',
            'name': 'Bombay Sapphire 750ml',
            'category': 'Gin',
            'unit': 'ขวด',
            'unit_cost': 1000.0,
            'ordering_cost': 700.0,
            'holding_cost_percentage': 0.20,
            'lead_time_days': 12,
            'base_demand': 18,
            'trend': 2.0,
            'seasonality': 0.25
        }
    ]
    
    cursor = conn.cursor()
    product_ids = []
    
    for product in products:
        cursor.execute("""
            INSERT INTO products (code, name, category, unit, unit_cost, 
                                ordering_cost, holding_cost_percentage, 
                                lead_time_days, current_stock)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            product['code'], product['name'], product['category'], 
            product['unit'], product['unit_cost'], product['ordering_cost'],
            product['holding_cost_percentage'], product['lead_time_days'],
            initial_stock(product)
        ))
        product_ids.append((cursor.lastrowid, product))
    
    conn.commit()
    return product_ids

def generate_sales_data(conn, product_ids, months=36):
    """Generate `months` of daily sales, the last one dated yesterday."""
    cursor = conn.cursor()

    end_date = shop_now().date() - timedelta(days=1)
    num_days = months * 30
    start_date = end_date - timedelta(days=num_days - 1)
    
    for product_id, product_info in product_ids:
        # Generate sales pattern
        sales = generate_seasonal_pattern(
            base_demand=product_info['base_demand'],
            num_days=num_days,
            trend=product_info['trend'],
            seasonality_strength=product_info['seasonality']
        )
        
        # Insert daily sales
        current_date = start_date
        for i in range(num_days):
            if sales[i] > 0:  # Only insert non-zero sales
                cursor.execute("""
                    INSERT INTO sales_history (product_id, sale_date, quantity)
                    VALUES (?, ?, ?)
                """, (product_id, current_date.strftime('%Y-%m-%d'), int(sales[i])))
            
            current_date += timedelta(days=1)
    
    conn.commit()
    print(f"Generated {num_days} days of sales data for {len(product_ids)} products")

def generate_recent_transactions(conn, product_ids):
    """Generate some recent transactions"""
    cursor = conn.cursor()
    
    transaction_types = ['in', 'out']
    notes = [
        'รับเข้าจากผู้จัดจำหน่าย',
        'จ่ายออกตามคำสั่งซื้อ',
        'ตรวจนับสต๊อก - ปรับปรุง',
        'รับคืนจากลูกค้า',
        'จ่ายให้สาขา'
    ]
    
    # Generate 50 random transactions in the last 30 days, none in the future.
    # Stored in UTC like SQLite's CURRENT_TIMESTAMP; the frontend shows Bangkok time.
    end_date = datetime.now(timezone.utc).replace(tzinfo=None)
    start_date = end_date - timedelta(days=30)
    window_minutes = 30 * 24 * 60

    for _ in range(50):
        product_id, _ = random.choice(product_ids)
        trans_type = random.choice(transaction_types)
        quantity = random.randint(10, 100)
        trans_date = start_date + timedelta(minutes=random.randint(0, window_minutes))
        note = random.choice(notes)
        
        cursor.execute("""
            INSERT INTO transactions 
            (product_id, transaction_type, quantity, transaction_date, note)
            VALUES (?, ?, ?, ?, ?)
        """, (product_id, trans_type, quantity, trans_date.strftime('%Y-%m-%d %H:%M:%S'), note))
    
    conn.commit()
    print("Generated 50 recent transactions")

def populate(conn):
    """Fill an empty schema with mock Products, Sales and transactions.

    Seeded, so every run produces the same shape of data relative to today.
    """
    random.seed(RANDOM_SEED)
    np.random.seed(RANDOM_SEED)

    print("Inserting products...")
    product_ids = insert_products(conn)
    print(f"Inserted {len(product_ids)} products")

    print("Generating 36 months of sales data...")
    generate_sales_data(conn, product_ids, months=36)

    print("Generating recent transactions...")
    generate_recent_transactions(conn, product_ids)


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

        print("\n✅ Mock data generation completed successfully!")
        print(f"Database file: {db.database_path()}")

        print("\nSummary:")
        for label, table in [("Products", "products"), ("Sales records", "sales_history"),
                             ("Transactions", "transactions")]:
            count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            print(f"  {label}: {count}")
    finally:
        conn.close()

if __name__ == "__main__":
    main()