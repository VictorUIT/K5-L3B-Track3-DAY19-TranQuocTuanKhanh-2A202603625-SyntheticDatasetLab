"""Task templates. make_task(seed) picks a template and its parameters.

Each task has a natural-language question, a reference SQL query (ground truth,
executed on every DB variant), and `ordered`: whether row order is part of the
answer (only when the question asks for an order).
"""
import random
from dataclasses import dataclass

from .db import CATEGORIES, CITIES, YEARS


@dataclass(frozen=True)
class Task:
    seed: int
    template: str
    question: str
    reference_sql: str
    ordered: bool


REV = "o.quantity * p.price"


def _count_city(r):
    c = r.choice(CITIES)
    return (f"How many customers live in '{c}'?",
            f"SELECT COUNT(*) FROM customers WHERE city = '{c}'", False)


def _cat_price(r):
    cat, p = r.choice(CATEGORIES), r.choice([20, 50, 100])
    return (f"List the names of products in category '{cat}' with price above {p}, "
            f"from most to least expensive (ties: lower product id first).",
            f"SELECT name FROM products WHERE category = '{cat}' AND price > {p} "
            f"ORDER BY price DESC, id ASC", True)


def _revenue_by_cat(r):
    return ("For each product category that has at least one order, compute total revenue "
            "(quantity x price over all its orders). Return category and revenue rounded to "
            "2 decimals, highest revenue first.",
            f"SELECT p.category, ROUND(SUM({REV}), 2) AS rev FROM orders o "
            f"JOIN products p ON p.id = o.product_id GROUP BY p.category ORDER BY rev DESC, p.category",
            True)


def _top_customers(r):
    n, y = r.choice([3, 5]), r.choice(YEARS)
    return (f"Find the top {n} customers by total amount spent (quantity x price) on orders placed "
            f"in {y}. Return customer name and total rounded to 2 decimals, highest first "
            f"(ties: lower customer id first).",
            f"SELECT c.name, ROUND(SUM({REV}), 2) AS total FROM orders o "
            f"JOIN products p ON p.id = o.product_id JOIN customers c ON c.id = o.customer_id "
            f"WHERE strftime('%Y', o.order_date) = '{y}' "
            f"GROUP BY c.id ORDER BY SUM({REV}) DESC, c.id ASC LIMIT {n}", True)


def _never_ordered(r):
    return ("List the names of customers who have never placed an order.",
            "SELECT name FROM customers WHERE id NOT IN (SELECT customer_id FROM orders)", False)


def _avg_qty_year(r):
    y = r.choice(YEARS)
    return (f"What is the average quantity per order for orders placed in {y}? Round to 2 decimals.",
            f"SELECT ROUND(AVG(quantity), 2) FROM orders WHERE order_date LIKE '{y}-%'", False)


def _city_most_orders(r):
    return ("Which city's customers placed the most orders in total? Return the city and the "
            "number of orders as one row (ties: alphabetically first city).",
            "SELECT c.city, COUNT(*) AS n FROM orders o JOIN customers c ON c.id = o.customer_id "
            "GROUP BY c.city ORDER BY n DESC, c.city ASC LIMIT 1", True)


def _products_k_customers(r):
    k = r.choice([4, 5, 6])
    return (f"List the names of products that were ordered by at least {k} distinct customers.",
            f"SELECT p.name FROM products p JOIN orders o ON o.product_id = p.id "
            f"GROUP BY p.id HAVING COUNT(DISTINCT o.customer_id) >= {k}", False)


def _best_month(r):
    y = r.choice(YEARS)
    return (f"In {y}, which month had the highest total revenue (quantity x price)? Return the "
            f"month as a 2-digit string like '03' and the revenue rounded to 2 decimals, as one "
            f"row (ties: earlier month).",
            f"SELECT strftime('%m', o.order_date) AS m, ROUND(SUM({REV}), 2) FROM orders o "
            f"JOIN products p ON p.id = o.product_id WHERE strftime('%Y', o.order_date) = '{y}' "
            f"GROUP BY m ORDER BY SUM({REV}) DESC, m ASC LIMIT 1", True)


def _above_avg_spend(r):
    return ("List the names of customers whose total spend (quantity x price over all their "
            "orders) is greater than the average total spend among customers who placed at "
            "least one order.",
            f"WITH s AS (SELECT o.customer_id AS cid, SUM({REV}) AS t FROM orders o "
            f"JOIN products p ON p.id = o.product_id GROUP BY o.customer_id) "
            f"SELECT c.name FROM s JOIN customers c ON c.id = s.cid "
            f"WHERE s.t > (SELECT AVG(t) FROM s)", False)


# ---- harder templates: NULLs, date math, integer division, self-join, window functions ----

def _unshipped_value(r):
    c = r.choice(CITIES)
    return (f"What is the total value (quantity x price) of orders not shipped yet, placed by "
            f"customers living in '{c}'? Round to 2 decimals; return 0 if there are none.",
            f"SELECT ROUND(COALESCE(SUM({REV}), 0), 2) FROM orders o "
            f"JOIN products p ON p.id = o.product_id JOIN customers c ON c.id = o.customer_id "
            f"WHERE o.ship_date IS NULL AND c.city = '{c}'", False)


def _avg_ship_days(r):
    y = r.choice(YEARS)
    return (f"For shipped orders placed in {y}, what is the average number of days between "
            f"order date and ship date? Round to 2 decimals.",
            f"SELECT ROUND(AVG(julianday(ship_date) - julianday(order_date)), 2) FROM orders "
            f"WHERE ship_date IS NOT NULL AND order_date LIKE '{y}-%'", False)


def _shipped_pct(r):
    y = r.choice(YEARS)
    return (f"What percentage of orders placed in {y} have been shipped? Return a number "
            f"between 0 and 100 rounded to 2 decimals.",
            f"SELECT ROUND(100.0 * COUNT(ship_date) / COUNT(*), 2) FROM orders "
            f"WHERE order_date LIKE '{y}-%'", False)


def _referrer_other_city(r):
    return ("List the names of customers who were referred by a customer living in a "
            "different city than their own.",
            "SELECT c.name FROM customers c JOIN customers ref ON ref.id = c.referrer_id "
            "WHERE ref.city <> c.city", False)


def _top_referrer(r):
    return ("Which customer referred the most other customers? Return their name and the "
            "number of customers they referred, as one row (ties: lower customer id).",
            "SELECT ref.name, COUNT(*) AS n FROM customers c JOIN customers ref ON ref.id = c.referrer_id "
            "GROUP BY ref.id ORDER BY n DESC, ref.id ASC LIMIT 1", True)


def _most_expensive_per_cat(r):
    return ("For each category, find its most expensive product (ties: lower product id). "
            "Return category and product name, ordered by category name.",
            "SELECT category, name FROM (SELECT category, name, ROW_NUMBER() OVER "
            "(PARTITION BY category ORDER BY price DESC, id ASC) AS rn FROM products) "
            "WHERE rn = 1 ORDER BY category", True)


def _first_order_category(r):
    return ("For each customer who placed at least one order, give the category of the product "
            "in their first order (earliest order_date; ties: lower order id). Return customer "
            "name and category, ordered by customer id.",
            "WITH f AS (SELECT customer_id, product_id, ROW_NUMBER() OVER (PARTITION BY customer_id "
            "ORDER BY order_date, id) AS rn FROM orders) "
            "SELECT c.name, p.category FROM f JOIN customers c ON c.id = f.customer_id "
            "JOIN products p ON p.id = f.product_id WHERE f.rn = 1 ORDER BY c.id", True)


def _growth_categories(r):
    y = r.choice([2023, 2024])
    case = lambda yy: f"SUM(CASE WHEN strftime('%Y', o.order_date) = '{yy}' THEN {REV} ELSE 0 END)"
    return (f"List the categories whose total revenue (quantity x price) in {y + 1} is strictly "
            f"greater than in {y}. A category with no orders in a year has revenue 0 that year.",
            f"SELECT p.category FROM products p LEFT JOIN orders o ON o.product_id = p.id "
            f"GROUP BY p.category HAVING COALESCE({case(y + 1)}, 0) > COALESCE({case(y)}, 0)", False)


def _active_months(r):
    k, y = r.choice([3, 4]), r.choice(YEARS)
    return (f"List the names of customers who placed orders in at least {k} different months "
            f"of {y}.",
            f"SELECT c.name FROM orders o JOIN customers c ON c.id = o.customer_id "
            f"WHERE strftime('%Y', o.order_date) = '{y}' GROUP BY c.id "
            f"HAVING COUNT(DISTINCT strftime('%m', o.order_date)) >= {k}", False)


HARD_TEMPLATES = {
    "unshipped_value": _unshipped_value,
    "avg_ship_days": _avg_ship_days,
    "shipped_pct": _shipped_pct,
    "referrer_other_city": _referrer_other_city,
    "top_referrer": _top_referrer,
    "most_expensive_per_cat": _most_expensive_per_cat,
    "first_order_category": _first_order_category,
    "growth_categories": _growth_categories,
    "active_months": _active_months,
}

EASY_TEMPLATES = {
    "count_city": _count_city,
    "cat_price": _cat_price,
    "revenue_by_cat": _revenue_by_cat,
    "top_customers": _top_customers,
    "never_ordered": _never_ordered,
    "avg_qty_year": _avg_qty_year,
    "city_most_orders": _city_most_orders,
    "products_k_customers": _products_k_customers,
    "best_month": _best_month,
    "above_avg_spend": _above_avg_spend,
}
TEMPLATES = {**EASY_TEMPLATES, **HARD_TEMPLATES}


def make_task(seed: int) -> Task:
    r = random.Random(f"task-{seed}")
    name = sorted(TEMPLATES)[seed % len(TEMPLATES)]  # round-robin so templates are balanced
    q, sql, ordered = TEMPLATES[name](r)
    return Task(seed, name, q, sql, ordered)
