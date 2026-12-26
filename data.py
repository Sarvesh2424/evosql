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

TRAIN = [
 ("How many customers are in Chennai?", "SELECT COUNT(*) FROM customers WHERE city='Chennai'"),
 ("What is the total revenue?", f"SELECT SUM(i.qty*p.price_paise)/100.0 {J} WHERE {D}"),
 ("Revenue by category", f"SELECT p.category, SUM(i.qty*p.price_paise)/100.0 {J} WHERE {D} GROUP BY 1"),
 ("Price of Product 3", "SELECT price_paise/100.0 FROM products WHERE name='Product 3'"),
 ("How many sales did we make in March 2026?", f"SELECT COUNT(*) FROM orders o WHERE {D} AND created_at LIKE '2026-03%'"),
 ("How many customers never ordered?", "SELECT COUNT(*) FROM customers WHERE id NOT IN (SELECT customer_id FROM orders)"),
 ("Units sold per category", f"SELECT p.category, SUM(i.qty) {J} WHERE {D} GROUP BY 1"),
 ("Most expensive product name", "SELECT name FROM products ORDER BY price_paise DESC LIMIT 1"),
]
HOLDOUT = [
 ("Total revenue from Salem customers", f"SELECT SUM(i.qty*p.price_paise)/100.0 {J} JOIN customers c ON c.id=o.customer_id WHERE {D} AND c.city='Salem'"),
 ("Average product price in toys", "SELECT AVG(price_paise)/100.0 FROM products WHERE category='toys'"),
 ("Number of sales per city", f"SELECT c.city, COUNT(*) FROM orders o JOIN customers c ON c.id=o.customer_id WHERE {D} GROUP BY 1"),
 ("How many products are in books?", "SELECT COUNT(*) FROM products WHERE category='books'"),
 ("Units sold of Product 5", f"SELECT SUM(i.qty) {J} WHERE {D} AND p.name='Product 5'"),
 ("Revenue in June 2026", f"SELECT SUM(i.qty*p.price_paise)/100.0 {J} WHERE {D} AND o.created_at LIKE '2026-06%'"),
]

def run_sql(sql):
    """Read-only execution. Returns normalised rows, or None on any error."""
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    steps = [0]
    def stop():
        steps[0] += 1
        return steps[0] > 5000  # kill runaway queries
    c.set_progress_handler(stop, 1000)
    try:
        if not sql.lstrip().lower().startswith(("select", "with")):
            return None
        rows = c.execute(sql).fetchmany(500)
        return sorted((tuple(round(v, 2) if isinstance(v, float) else v for v in row) for row in rows), key=repr)
    except sqlite3.Error:
        return None
    finally:
        c.close()
