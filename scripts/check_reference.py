"""Sanity check the environment before blaming the model.

For N seeds: the reference SQL must PASS its own verifier, and we count tasks whose
answer is degenerate (empty) or identical on all DB variants (then the hidden DBs
cannot catch a hardcoded answer for that task).

    python scripts/check_reference.py --n 200
"""
import argparse
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sqlenv import build_db, make_task, verify  # noqa: E402
from sqlenv.sandbox import run_untrusted  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--n", type=int, default=200)
args = ap.parse_args()

fails, empty, same_all = [], Counter(), Counter()
per_tpl = Counter()
for seed in range(args.n):
    t = make_task(seed)
    per_tpl[t.template] += 1
    v = verify(t, t.reference_sql)
    if not v.passed:
        fails.append((seed, t.template, v.reason))
    results = []
    for variant in (0, 1, 2):
        conn = build_db(seed, variant)
        results.append(run_untrusted(conn, t.reference_sql)[1])
        conn.close()
    if not results[0]:
        empty[t.template] += 1
    if results[0] == results[1] == results[2]:
        same_all[t.template] += 1

print(f"seeds: {args.n}   reference PASS: {args.n - len(fails)}/{args.n}")
print(f"{'template':<22}{'tasks':>6}{'empty@v0':>10}{'same on 3 DBs':>15}")
for name in sorted(per_tpl):
    print(f"{name:<22}{per_tpl[name]:>6}{empty[name]:>10}{same_all[name]:>15}")
for f in fails[:10]:
    print("FAIL", f)
sys.exit(1 if fails else 0)
