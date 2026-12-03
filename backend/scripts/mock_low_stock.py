"""Demo helper: reset every Product to 1000 units, then push 5 random ones below their Reorder Point.

Run from backend/:  python -m scripts.mock_low_stock
"""
import random

import db
from policies import get_inventory_policy

RESET_STOCK = 1000
LOW_STOCK_PRODUCTS = 5


def main():
    with db.connection() as conn:
        conn.execute("UPDATE products SET current_stock = ?", (RESET_STOCK,))
        print(f"Reset all products to {RESET_STOCK} stock.")

        products = [dict(row) for row in conn.execute("SELECT * FROM products").fetchall()]
        targets = random.sample(products, min(LOW_STOCK_PRODUCTS, len(products)))
        print(f"\nTargeting {len(targets)} products to be low stock:")

        for product in targets:
            policy = get_inventory_policy(conn, product)
            if policy.reorder_point is None:
                print(f" - {product['name']}: Too few sales for a Reorder Point, skipping.")
                continue

            # Somewhere between 50% and 90% of the Reorder Point.
            rop = policy.reorder_point
            new_stock = int(rop * random.uniform(0.5, 0.9)) if rop > 0 else 0
            conn.execute("UPDATE products SET current_stock = ? WHERE id = ?", (new_stock, product["id"]))
            print(f" - {product['name']}: basis={policy.basis}, ROP={rop}, Set Stock -> {new_stock}")

        conn.commit()


if __name__ == "__main__":
    print("Starting mock data generation...")
    main()
