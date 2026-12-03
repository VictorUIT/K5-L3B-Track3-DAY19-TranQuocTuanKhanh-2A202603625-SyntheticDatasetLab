"""Shared prompt + Ollama client used by probe_model.py and generate.py."""
import json
import re
import urllib.request

PROMPT = """You are given a SQLite database with this schema:

{schema}

Question: {question}

Write ONE SQLite SELECT query that answers the question. Return only the query in a ```sql code block."""


def ask_ollama(model, prompt, temperature, host="http://localhost:11434"):
    body = json.dumps({"model": model, "prompt": prompt, "stream": False,
                       "options": {"temperature": temperature}}).encode()
    req = urllib.request.Request(f"{host}/api/generate", body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.loads(r.read())["response"]


def extract_sql(text):
    m = re.search(r"```(?:sql)?\s*(.*?)```", text, re.S | re.I)
    return (m.group(1) if m else text).strip()
