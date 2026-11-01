"""Export Products and Sales history to CSV files in the current directory.

Run from backend/:  python -m scripts.export_products
"""
import os

import pandas as pd

import db

PRODUCT_OUTPUT = "product_data.csv"
SALES_OUTPUT = "sales_data.csv"

SALES_QUERY = """
    SELECT s.id, p.code AS product_code, p.name AS product_name, s.sale_date, s.quantity
    FROM sales_history s
    JOIN products p ON s.product_id = p.id
    ORDER BY s.sale_date DESC
"""


def export_data():
    if not os.path.exists(db.database_path()):
        print(f"Error: Database {db.database_path()} not found.")
        return

    with db.connection() as conn:
        print(f"Exporting products to {PRODUCT_OUTPUT}...")
        products = pd.read_sql_query("SELECT * FROM products", conn)
        products.to_csv(PRODUCT_OUTPUT, index=False, encoding="utf-8-sig")  # BOM so Excel shows Thai
        print(f"Successfully exported {len(products)} products.")

        print(f"Exporting sales history to {SALES_OUTPUT}...")
        sales = pd.read_sql_query(SALES_QUERY, conn)
        sales.to_csv(SALES_OUTPUT, index=False, encoding="utf-8-sig")
        print(f"Successfully exported {len(sales)} sales records.")


if __name__ == "__main__":
    export_data()
