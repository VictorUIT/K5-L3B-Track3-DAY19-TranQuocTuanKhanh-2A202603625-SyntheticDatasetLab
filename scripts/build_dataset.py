"""Step 2: re-grade every logged attempt with the verifier, filter, and count.

Needs no model: anyone can rerun it on data/attempts.jsonl and get the same numbers.

    python scripts/build_dataset.py

Writes:
  data/dataset.jsonl   kept: PASS attempts, deduplicated per task by normalized SQL
  data/rejected.jsonl  every FAIL attempt with its reason (+ PASS duplicates, reason 'duplicate')
  data/pairs.jsonl     preference pairs (chosen PASS, rejected FAIL) for tasks with both
  data/stats.json      all counts below
"""
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from sqlenv import SCHEMA_SQL, make_task, verify  # noqa: E402
from sqlenv.tasks import HARD_TEMPLATES  # noqa: E402

DATA = ROOT / "data"


def category(reason: str) -> str:
    for key, cat in [("hidden DB", "correct on visible DB only"),
                     ("not authorized", "not read-only"), ("timeout", "timeout"),
                     ("sql error", "sql error"), ("rejected", "multiple statements"),
                     ("empty query", "empty"), ("column count", "wrong column count"),
                     ("row count", "wrong row count"), ("wrong order", "wrong order"),
                     ("wrong values", "wrong values")]:
        if key in reason:
            return cat
    return "other"


def norm_sql(sql: str) -> str:
    return re.sub(r"\s+", " ", sql.strip().rstrip(";")).lower()


attempts = [json.loads(l) for l in (DATA / "attempts.jsonl").read_text(encoding="utf-8").splitlines()]
kept, rejected, seen = [], [], set()
by_task = defaultdict(lambda: {"pass": [], "fail": []})
regrade_mismatch = 0

for a in attempts:
    task = make_task(a["seed"])
    v = verify(task, a["sql"])  # re-grade: numbers come from the verifier, not the log
    regrade_mismatch += v.label != a["verdict"]
    base = {"seed": a["seed"], "attempt": a["attempt"], "template": task.template,
            "difficulty": "hard" if task.template in HARD_TEMPLATES else "easy",
            "question": task.question, "sql": a["sql"]}
    if v.passed:
        by_task[a["seed"]]["pass"].append(base)
        key = (a["seed"], norm_sql(a["sql"]))
        if key in seen:
            rejected.append({**base, "verdict": "PASS", "reason": "duplicate of a kept answer",
                             "category": "duplicate"})
        else:
            seen.add(key)
            kept.append({**base, "verifier": v.reason})
    else:
        by_task[a["seed"]]["fail"].append({**base, "reason": v.reason})
        rejected.append({**base, "verdict": "FAIL", "reason": v.reason, "category": category(v.reason)})

pairs = []
for seed, g in sorted(by_task.items()):
    for chosen, rej in zip(g["pass"], g["fail"]):
        pairs.append({"seed": seed, "template": chosen["template"], "question": chosen["question"],
                      "chosen": chosen["sql"], "rejected": rej["sql"], "rejected_reason": rej["reason"]})


def dump(name, rows):
    with (DATA / name).open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


dump("dataset.jsonl", kept)
dump("rejected.jsonl", rejected)
dump("pairs.jsonl", pairs)

n = len(attempts)
n_pass = sum(len(g["pass"]) for g in by_task.values())
per_tpl = defaultdict(lambda: [0, 0])
for a in attempts:
    per_tpl[a["template"]][0] += 1
for g in by_task.values():
    for p in g["pass"]:
        per_tpl[p["template"]][1] += 1
tasks_status = Counter("all PASS" if not g["fail"] else "all FAIL" if not g["pass"] else "mixed"
                       for g in by_task.values())
stats = {
    "attempts": n, "tasks": len(by_task), "pass": n_pass, "fail": n - n_pass,
    "pass_rate": round(n_pass / n, 3) if n else None,
    "kept_unique": len(kept), "duplicates_dropped": n_pass - len(kept),
    "rejected_by_category": dict(Counter(r["category"] for r in rejected).most_common()),
    "tasks_by_outcome": dict(tasks_status), "preference_pairs": len(pairs),
    "pass_rate_easy": None, "pass_rate_hard": None,
    "per_template": {t: {"attempts": c[0], "pass": c[1]} for t, c in sorted(per_tpl.items())},
    "regrade_mismatch_vs_log": regrade_mismatch,
    "schema": SCHEMA_SQL,
}
for lvl, names in [("easy", lambda t: t not in HARD_TEMPLATES), ("hard", lambda t: t in HARD_TEMPLATES)]:
    a_ = sum(c[0] for t, c in per_tpl.items() if names(t))
    p_ = sum(c[1] for t, c in per_tpl.items() if names(t))
    stats[f"pass_rate_{lvl}"] = round(p_ / a_, 3) if a_ else None
(DATA / "stats.json").write_text(json.dumps(stats, indent=2, ensure_ascii=False), encoding="utf-8")

print(f"attempts={n} tasks={len(by_task)} PASS={n_pass} FAIL={n - n_pass} p={stats['pass_rate']}")
print(f"p easy={stats['pass_rate_easy']}  p hard={stats['pass_rate_hard']}")
print(f"kept (unique PASS)={len(kept)}  duplicates dropped={n_pass - len(kept)}  pairs={len(pairs)}")
print(f"tasks: {dict(tasks_status)}")
print("rejected by category:", stats["rejected_by_category"])
print(f"{'template':<24}{'attempts':>9}{'pass':>6}")
for t, c in sorted(per_tpl.items()):
    print(f"{t:<24}{c[0]:>9}{c[1]:>6}")
print(f"re-grade mismatches vs log: {regrade_mismatch}")
