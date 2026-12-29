import random, sqlite3
from pathlib import Path

DB = Path("shop.db")
SCHEMA = """
CREATE TABLE customers(id INTEGER PRIMARY KEY, name TEXT, city TEXT, signup_date TEXT);
CREATE TABLE products(id INTEGER PRIMARY KEY, name TEXT, category TEXT, price_paise INTEGER);
CREATE TABLE orders(id INTEGER PRIMARY KEY, customer_id INTEGER, status TEXT, created_at TEXT);
CREATE TABLE order_items(order_id INTEGER, product_id INTEGER, qty INTEGER);
"""

def build():
    if DB.exists():
        return
    r = random.Random(7)
    c = sqlite3.connect(DB)
    c.executescript(SCHEMA)
    for i in range(1, 61):
        c.execute("INSERT INTO customers VALUES(?,?,?,?)", (i, f"Customer {i}",
            r.choice(["Chennai", "Coimbatore", "Madurai", "Salem"]), f"2025-{r.randint(1,12):02}-{r.randint(1,28):02}"))
    for i in range(1, 21):
        c.execute("INSERT INTO products VALUES(?,?,?,?)", (i, f"Product {i}",
            r.choice(["books", "toys", "electronics"]), r.randint(100, 5000) * 100))
    for i in range(1, 301):
        c.execute("INSERT INTO orders VALUES(?,?,?,?)", (i, r.randint(1, 55),
            r.choice(["delivered"] * 3 + ["cancelled", "returned"]), f"2026-{r.randint(1,11):02}-{r.randint(1,28):02}"))
        for p in r.sample(range(1, 21), r.randint(1, 3)):
            c.execute("INSERT INTO order_items VALUES(?,?,?)", (i, p, r.randint(1, 4)))
    c.commit()
    c.close()

J = "FROM order_items i JOIN orders o ON o.id=i.order_id JOIN products p ON p.id=i.product_id"
D = "o.status='delivered'"