"""Run untrusted SQL read-only, one statement, with a time and row limit."""
import sqlite3
import time

ALLOWED = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION,
           getattr(sqlite3, "SQLITE_RECURSIVE", 33)}
TIMEOUT_S = 2.0
MAX_ROWS = 5000


class SQLRejected(Exception):
    pass


def _authorizer(action, *_):
    return sqlite3.SQLITE_OK if action in ALLOWED else sqlite3.SQLITE_DENY


def clean_sql(sql: str) -> str:
    sql = (sql or "").strip()
    while sql.endswith(";"):
        sql = sql[:-1].rstrip()
    return sql


def run_untrusted(conn: sqlite3.Connection, sql: str):
    """Return (column_names, rows). Raise SQLRejected with a reason on any problem."""
    sql = clean_sql(sql)
    if not sql:
        raise SQLRejected("empty query")
    deadline = time.monotonic() + TIMEOUT_S
    conn.execute("PRAGMA query_only = ON")
    conn.set_authorizer(_authorizer)
    conn.set_progress_handler(lambda: 1 if time.monotonic() > deadline else 0, 1000)
    try:
        cur = conn.execute(sql)
        rows = cur.fetchmany(MAX_ROWS + 1)
    except sqlite3.ProgrammingError as e:  # e.g. more than one statement
        raise SQLRejected(f"rejected: {e}") from None
    except sqlite3.DatabaseError as e:
        msg = str(e)
        if "interrupted" in msg:
            msg = f"timeout after {TIMEOUT_S}s"
        elif "not authorized" in msg:
            msg = "not authorized (only read-only SELECT is allowed)"
        raise SQLRejected(f"sql error: {msg}") from None
    finally:
        conn.set_authorizer(None)
        conn.set_progress_handler(None, 0)
    if len(rows) > MAX_ROWS:
        raise SQLRejected(f"too many rows (> {MAX_ROWS})")
    cols = [d[0] for d in cur.description] if cur.description else []
    return cols, rows
