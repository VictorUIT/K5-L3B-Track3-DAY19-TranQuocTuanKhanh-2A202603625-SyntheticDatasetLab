"""Gym-style environment.

    env = SQLEnv()
    obs = env.reset(seed)                 # {'question', 'schema', 'steps_left'}
    obs, reward, done, info = env.step({"type": "query",  "sql": "SELECT ..."})  # explore, see rows
    obs, reward, done, info = env.step({"type": "submit", "sql": "SELECT ..."})  # graded by verifier

Exploration queries run on the visible DB (variant 0) only. A submission is
graded by verify() on the visible DB and two hidden DBs. The episode ends on
submit, or with FAIL when steps run out. Every step is kept in env.trajectory.
"""
from .db import SCHEMA_SQL, build_db
from .sandbox import SQLRejected, run_untrusted
from .tasks import make_task
from .verifier import verify

PREVIEW_ROWS = 20


class SQLEnv:
    def __init__(self, max_steps: int = 4):
        self.max_steps = max_steps
        self.task = None

    def reset(self, seed: int) -> dict:
        self.task = make_task(seed)
        if getattr(self, "conn", None):
            self.conn.close()
        self.conn = build_db(seed, variant=0)
        self.steps = 0
        self.done = False
        self.trajectory = []
        return self._obs()

    def _obs(self, **extra):
        return {"question": self.task.question, "schema": SCHEMA_SQL,
                "steps_left": self.max_steps - self.steps, **extra}

    def step(self, action: dict):
        if self.task is None or self.done:
            raise RuntimeError("call reset() first")
        kind, sql = action.get("type"), action.get("sql", "")
        self.steps += 1
        reward, info = 0.0, {}

        if kind == "query":
            try:
                cols, rows = run_untrusted(self.conn, sql)
                result = {"columns": cols, "rows": rows[:PREVIEW_ROWS], "n_rows": len(rows)}
            except SQLRejected as e:
                result = {"error": str(e)}
            obs = self._obs(result=result)
            if self.steps >= self.max_steps:
                self.done, info = True, {"verdict": "FAIL", "reason": "out of steps without submit"}
        elif kind == "submit":
            v = verify(self.task, sql)
            self.done, reward = True, float(v.passed)
            info = {"verdict": v.label, "reason": v.reason, **v.details}
            obs = self._obs()
        else:
            obs = self._obs(result={"error": f"unknown action type {kind!r}; use 'query' or 'submit'"})
            if self.steps >= self.max_steps:
                self.done, info = True, {"verdict": "FAIL", "reason": "out of steps without submit"}

        self.trajectory.append({"step": self.steps, "action": action, "obs": obs.get("result"),
                                "reward": reward, **info})
        return obs, reward, self.done, info
