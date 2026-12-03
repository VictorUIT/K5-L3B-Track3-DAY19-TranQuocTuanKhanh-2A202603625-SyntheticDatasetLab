"""Build a small shop database deterministically from (seed, variant).

variant 0 is the DB the model can see and query.
variants 1, 2 are hidden DBs: same schema and vocabulary, different rows.
The verifier checks answers on all of them, so a hardcoded answer copied
from variant 0 does not pass.
"""
import datetime
import random
import sqlite3

CITIES = ["Ha Noi", "Da Nang", "Hue", "Can Tho", "Hai Phong", "Nha Trang"]
CATEGORIES = ["book", "electronics", "toy", "food", "clothing"]
YEARS = [2023, 2024, 2025]
FIRST = ["An", "Binh", "Chi", "Dung", "Giang", "Hoa", "Khanh", "Linh", "Minh", "Nam",
         "Phuong", "Quan", "Son", "Thao", "Trang", "Tuan", "Vy", "Yen"]
LAST = ["Nguyen", "Tran", "Le", "Pham", "Hoang", "Vu", "Dang", "Bui", "Do", "Ngo"]
ITEMS = {
    "book": ["Novel", "Cookbook", "Atlas", "Comic", "Dictionary", "Textbook"],
    "electronics": ["Headphones", "Charger", "Mouse", "Keyboard", "Speaker", "Webcam"],
    "toy": ["Puzzle", "Robot", "Doll", "Kite", "Blocks", "Yo-yo"],
    "food": ["Coffee", "Tea", "Rice", "Noodles", "Honey", "Cashews"],
    "clothing": ["Shirt", "Hat", "Scarf", "Jacket", "Socks", "Ao Dai"],
}

SCHEMA_SQL = """\
CREATE TABLE customers (
  id INTEGER PRIMARY KEY,
  name TEXT NOT NULL,
  city TEXT NOT NULL,
  joined_year INTEGER NOT NULL,
  referrer_id INTEGER REFERENCES customers(id)  -- customer who referred them; NULL if none
);
CREATE TABLE products (
  id INTEGER PRIMARY KEY,
  name TEXT NOT NULL,
  category TEXT NOT NULL,
  price REAL NOT NULL
);
CREATE TABLE orders (
  id INTEGER PRIMARY KEY,
  customer_id INTEGER NOT NULL REFERENCES customers(id),
  product_id INTEGER NOT NULL REFERENCES products(id),
  quantity INTEGER NOT NULL,
  order_date TEXT NOT NULL,  -- 'YYYY-MM-DD'
  ship_date TEXT            -- 'YYYY-MM-DD'; NULL if not shipped yet
);"""


def build_db(seed: int, variant: int = 0) -> sqlite3.Connection:
    rng = random.Random(f"db-{seed}-{variant}")
    conn = sqlite3.connect(":memory:")
    conn.executescript(SCHEMA_SQL)

    n_cust = rng.randint(25, 35)
    customers = [
        (i, f"{rng.choice(FIRST)} {rng.choice(LAST)}", rng.choice(CITIES), rng.choice([2021, 2022] + YEARS),
         rng.randint(1, i - 1) if i > 1 and rng.random() < 0.6 else None)
        for i in range(1, n_cust + 1)
    ]
    conn.executemany("INSERT INTO customers VALUES (?,?,?,?,?)", customers)

    products, pid = [], 1
    for cat in CATEGORIES:
        for item in rng.sample(ITEMS[cat], rng.randint(3, 5)):
            products.append((pid, item, cat, round(rng.uniform(5, 200), 2)))
            pid += 1
    conn.executemany("INSERT INTO products VALUES (?,?,?,?)", products)

    # ~20% of customers never order, so anti-join tasks are non-trivial.
    buyers = rng.sample([c[0] for c in customers], int(n_cust * 0.8))
    orders = []
    for oid in range(1, rng.randint(120, 180) + 1):
        od = datetime.date(rng.choice(YEARS), rng.randint(1, 12), rng.randint(1, 28))
        sd = (od + datetime.timedelta(days=rng.randint(0, 14))).isoformat() if rng.random() < 0.75 else None
        orders.append((oid, rng.choice(buyers), rng.choice(products)[0],
                       rng.randint(1, 5), od.isoformat(), sd))
    conn.executemany("INSERT INTO orders VALUES (?,?,?,?,?,?)", orders)
    conn.commit()
    return conn
