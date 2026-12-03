"""Step 1: let the model attempt tasks; log EVERY attempt (raw), PASS or FAIL.

    python scripts/generate.py --start 2000 --tasks 38 --k 4 --model qwen2.5:7b

Appends to data/attempts.jsonl and skips (seed, attempt) pairs already there, so an
interrupted run can be resumed with the same command.
"""
import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from sqlenv import SQLEnv  # noqa: E402
from probe_lib import PROMPT, ask_ollama, extract_sql  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--start", type=int, default=2000)
ap.add_argument("--tasks", type=int, default=38)
ap.add_argument("--k", type=int, default=4)
ap.add_argument("--model", default="qwen2.5:7b")
ap.add_argument("--temperature", type=float, default=0.8)
ap.add_argument("--out", default=str(ROOT / "data" / "attempts.jsonl"))
args = ap.parse_args()

out = Path(args.out)
out.parent.mkdir(parents=True, exist_ok=True)
done = set()
if out.exists():
    for line in out.read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        done.add((r["seed"], r["attempt"]))

env = SQLEnv()
t0, n_new = time.time(), 0
with out.open("a", encoding="utf-8") as f:
    for seed in range(args.start, args.start + args.tasks):
        for attempt in range(args.k):
            if (seed, attempt) in done:
                continue
            obs = env.reset(seed)
            prompt = PROMPT.format(**obs)
            try:
                raw = ask_ollama(args.model, prompt, args.temperature)
            except Exception as e:  # keep going; record the failure honestly
                raw = f"<<generation error: {e}>>"
            sql = extract_sql(raw)
            _, reward, _, info = env.step({"type": "submit", "sql": sql})
            rec = {"seed": seed, "attempt": attempt, "template": env.task.template,
                   "question": env.task.question, "model": args.model,
                   "temperature": args.temperature, "raw_response": raw, "sql": sql,
                   "verdict": info["verdict"], "reason": info["reason"]}
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            f.flush()
            n_new += 1
            print(f"[{n_new}] seed={seed} a={attempt} {env.task.template:<24} {info['verdict']}  "
                  f"{info['reason'][:60]}", flush=True)
print(f"new attempts: {n_new}  ({time.time() - t0:.0f}s)")
