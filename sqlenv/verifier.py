"""verify(task, sql) -> Verdict(PASS/FAIL, reason).

Checks, in order:
  1. the SQL is a single read-only statement that runs within the time limit;
  2. on the visible DB (variant 0) and two hidden DBs (variants 1, 2) its result
     equals the reference query's result:
       - same number of columns (column names are ignored),
       - same rows as a multiset, or as a list when task.ordered,
       - numbers compared after rounding to 2 decimals, so 7 == 7.0;
       - text compared exactly.
Passing on the visible DB but failing on a hidden one is reported separately:
it usually means the answer was hardcoded from rows the model saw.
"""
from collections import Counter
from dataclasses import dataclass, field

from .db import build_db
from .sandbox import SQLRejected, run_untrusted
from .tasks import Task

VARIANTS = (0, 1, 2)


@dataclass
class Verdict:
    passed: bool
    reason: str
    details: dict = field(default_factory=dict)

    @property
    def label(self):
        return "PASS" if self.passed else "FAIL"


def _norm_cell(v):
    if isinstance(v, bool):
        v = int(v)
    if isinstance(v, (int, float)):
        return ("num", round(float(v), 2))
    if v is None:
        return ("null", None)
    return ("str", str(v))


def _norm(rows):
    return [tuple(_norm_cell(c) for c in row) for row in rows]


def _same(got, exp, ordered):
    return got == exp if ordered else Counter(got) == Counter(exp)


def verify(task: Task, sql: str) -> Verdict:
    for variant in VARIANTS:
        conn = build_db(task.seed, variant)
        try:
            _, exp_rows = run_untrusted(conn, task.reference_sql)
            exp = _norm(exp_rows)
            try:
                _, got_rows = run_untrusted(conn, sql)
            except SQLRejected as e:
                return Verdict(False, str(e), {"variant": variant})
        finally:
            conn.close()
        got = _norm(got_rows)

        if exp and got and len(got[0]) != len(exp[0]):
            return Verdict(False, f"wrong column count: expected {len(exp[0])}, got {len(got[0])}",
                           {"variant": variant})
        if not _same(got, exp, task.ordered):
            if variant > 0:
                return Verdict(False, f"correct on visible DB but wrong on hidden DB #{variant} "
                                      f"(likely hardcoded or overfitted to visible rows)",
                               {"variant": variant})
            if task.ordered and _same(got, exp, ordered=False):
                why = "right rows, wrong order"
            elif len(got) != len(exp):
                why = f"wrong row count: expected {len(exp)}, got {len(got)}"
            else:
                why = "wrong values"
            return Verdict(False, why, {"variant": variant, "expected": exp_rows[:5], "got": got_rows[:5]})
    return Verdict(True, f"matches reference on {len(VARIANTS)} DBs (1 visible + {len(VARIANTS) - 1} hidden)")
