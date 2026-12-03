"""Measure the model's pass rate p before generating a big dataset.

Uses a local Ollama model (free). One shot per attempt: the model sees schema +
question and submits a SQL query; the environment grades it.

    python scripts/probe_model.py --tasks 10 --k 3 --model qwen2.5:7b
"""
import argparse
import sys
import time
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sqlenv import SQLEnv  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))
from probe_lib import PROMPT, ask_ollama, extract_sql  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--tasks", type=int, default=10)
ap.add_argument("--k", type=int, default=3)
ap.add_argument("--start", type=int, default=1000, help="first seed")
ap.add_argument("--model", default="qwen2.5:7b")
ap.add_argument("--temperature", type=float, default=0.8)
args = ap.parse_args()

env = SQLEnv()
per_task = defaultdict(list)
t0 = time.time()
for seed in range(args.start, args.start + args.tasks):
    for _ in range(args.k):
        obs = env.reset(seed)
        sql = extract_sql(ask_ollama(args.model, PROMPT.format(**obs), args.temperature))
        _, reward, _, info = env.step({"type": "submit", "sql": sql})
        per_task[seed].append(reward)
        print(f"seed={seed} {env.task.template:<22} {info['verdict']}  {info['reason'][:70]}", flush=True)

flat = [r for rs in per_task.values() for r in rs]
mixed = sum(1 for rs in per_task.values() if 0 < sum(rs) < len(rs))
print(f"\nmodel={args.model} T={args.temperature}  attempts={len(flat)}  PASS={int(sum(flat))}  "
      f"p={sum(flat) / len(flat):.2f}  tasks with both PASS and FAIL: {mixed}/{len(per_task)}  "
      f"({time.time() - t0:.0f}s)")
