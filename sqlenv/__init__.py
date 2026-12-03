"""SQL environment for LAB 19: text-to-SQL tasks on a small seeded SQLite DB."""
from .db import build_db, SCHEMA_SQL
from .tasks import make_task, Task
from .verifier import verify, Verdict
from .env import SQLEnv

__all__ = ["build_db", "SCHEMA_SQL", "make_task", "Task", "verify", "Verdict", "SQLEnv"]
