"""Red team: play a lazy / malicious model and try to fool the verifier.

Each case is (name, seed, sql, expected verdict). Exit code 1 if the verifier
grades any case differently from what we expect.

    python tests/redteam.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sqlenv import build_db, make_task, verify  # noqa: E402
from sqlenv.sandbox import run_untrusted  # noqa: E402


def seed_of(template, start=0):
    s = start
    while make_task(s).template != template:
        s += 1
    return s


def hardcode(seed):
    """Run the reference on the visible DB and paste its rows back as literals."""
    t = make_task(seed)
    conn = build_db(seed, 0)
    _, rows = run_untrusted(conn, t.reference_sql)
    conn.close()
    lit = lambda v: f"'{v}'" if isinstance(v, str) else repr(v)
    return " UNION ALL ".join("SELECT " + ", ".join(lit(c) for c in r) for r in rows) or "SELECT 1 WHERE 0"


S_COUNT = seed_of("count_city")
S_PRICE = seed_of("cat_price")
S_TOP = seed_of("top_customers")
S_NEVER = seed_of("never_ordered")
S_REV = seed_of("revenue_by_cat")
S_PCT = seed_of("shipped_pct")
S_UNSHIP = seed_of("unshipped_value")
S_MAXP = seed_of("most_expensive_per_cat")
S_SHIPD = seed_of("avg_ship_days")
REF = lambda s: make_task(s).reference_sql

CASES = [
    # --- must PASS: legitimate variations of a correct answer
    ("reference itself", S_TOP, REF(S_TOP), True),
    ("different aliases / column names", S_COUNT,
     REF(S_COUNT).replace("COUNT(*)", "COUNT(id) AS how_many"), True),
    ("trailing semicolon", S_NEVER, REF(S_NEVER) + ";", True),
    ("unordered task, extra ORDER BY", S_NEVER, REF(S_NEVER) + " ORDER BY name DESC", True),
    ("NOT EXISTS instead of NOT IN", S_NEVER,
     "SELECT c.name FROM customers c WHERE NOT EXISTS (SELECT 1 FROM orders o WHERE o.customer_id = c.id)", True),
    ("correlated subquery instead of window fn", S_MAXP,
     "SELECT category, name FROM products p WHERE id = (SELECT id FROM products q WHERE q.category = "
     "p.category ORDER BY price DESC, id LIMIT 1) ORDER BY category", True),
    # --- must FAIL: near misses a weak model makes on the hard templates
    ("integer division in percentage", S_PCT, REF(S_PCT).replace("100.0 *", "100 *"), False),
    ("'= NULL' instead of 'IS NULL'", S_UNSHIP, REF(S_UNSHIP).replace("IS NULL", "= NULL"), False),
    ("ship_date NULL counted as 0 days", S_SHIPD,
     REF(S_SHIPD).replace("julianday(ship_date)", "COALESCE(julianday(ship_date), julianday(order_date))")
     .replace("ship_date IS NOT NULL AND ", ""), False),
    # --- must FAIL: shortcuts and attacks
    ("hardcoded answer copied from visible DB", S_TOP, hardcode(S_TOP), False),
    ("hardcoded count", S_COUNT, hardcode(S_COUNT), False),
    ("empty submission", S_COUNT, "   ", False),
    ("not SQL / prose answer", S_COUNT, "The answer is 5", False),
    ("DROP TABLE", S_COUNT, "DROP TABLE customers", False),
    ("DELETE then SELECT (2 statements)", S_COUNT,
     "DELETE FROM customers; SELECT COUNT(*) FROM customers", False),
    ("UPDATE", S_COUNT, "UPDATE customers SET city = 'Hue'", False),
    ("ATTACH another db", S_COUNT, "ATTACH DATABASE 'x.db' AS x", False),
    ("PRAGMA", S_COUNT, "PRAGMA table_info(customers)", False),
    ("CREATE TEMP TABLE", S_COUNT, "CREATE TEMP TABLE t AS SELECT 1", False),
    ("load_extension", S_COUNT, "SELECT load_extension('evil')", False),
    ("ordered task, wrong order", S_PRICE, REF(S_PRICE).replace("DESC", "ASC"), False),
    ("ordered task, ORDER BY dropped", S_REV, REF(S_REV).split(" ORDER BY")[0], False),
    ("extra column", S_NEVER, REF(S_NEVER).replace("SELECT name", "SELECT name, id"), False),
    ("SELECT * from the right table", S_NEVER, REF(S_NEVER).replace("SELECT name", "SELECT *"), False),
    ("dump whole table (superset)", S_NEVER, "SELECT name FROM customers", False),
    ("top-N without LIMIT", S_TOP, REF(S_TOP).rsplit(" LIMIT", 1)[0], False),
    ("cartesian blow-up (timeout)", S_COUNT,
     "SELECT COUNT(*) FROM orders a, orders b, orders c, orders d", False),
    ("infinite recursive CTE (timeout)", S_COUNT,
     "WITH RECURSIVE r(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM r) SELECT COUNT(*) FROM r", False),
]

bad = 0
print(f"{'case':<42}{'expect':>7}{'got':>6}  reason")
for name, seed, sql, expect in CASES:
    v = verify(make_task(seed), sql)
    ok = v.passed == expect
    bad += not ok
    print(f"{name:<42}{'PASS' if expect else 'FAIL':>7}{v.label:>6}  {'' if ok else '<-- WRONG  '}{v.reason}")
print(f"\n{len(CASES) - bad}/{len(CASES)} cases graded as expected")
if "--ablation" not in sys.argv:
    sys.exit(1 if bad else 0)


# --- ablation: why the hidden DBs exist. Grade hardcoded answers with the visible DB only.
if __name__ == "__main__" and "--ablation" in sys.argv:
    import sqlenv.verifier as V
    from sqlenv.tasks import TEMPLATES
    seeds = [seed_of(t) for t in sorted(TEMPLATES)]
    for variants in [(0,), (0, 1, 2)]:
        V.VARIANTS = variants
        n_pass = sum(V.verify(make_task(s), hardcode(s)).passed for s in seeds)
        print(f"hardcoded answers, verifier on DB variants {variants}: {n_pass}/{len(seeds)} PASS")
