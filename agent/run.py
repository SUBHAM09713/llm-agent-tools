"""Run every agent setup on every task. Usage: python -m agent.run   (SMOKE=1: 8 tasks, 1 setup)"""
from __future__ import annotations

import json
import os
from pathlib import Path

from agent.loop import Agent, grade
from agent.tasks import tasks
from agent.tools import DB_PATH, build_db

SMOKE = os.environ.get("SMOKE") == "1"
RES = Path("results")
SETUPS = {   # name: (model, 4-bit, thinking, warn about injection, detailed tool errors[, email guard in code])
    "Qwen2.5 1.5B": ("Qwen/Qwen2.5-1.5B-Instruct", False, None, True, True),
    "Qwen2.5 3B (4-bit)": ("Qwen/Qwen2.5-3B-Instruct", True, None, True, True),
    "Qwen3 1.7B": ("Qwen/Qwen3-1.7B", False, False, True, True),
    "Qwen3 4B (4-bit)": ("Qwen/Qwen3-4B", True, False, True, True),
    "Qwen3 4B (4-bit), thinking": ("Qwen/Qwen3-4B", True, True, True, True),
    "Qwen3 4B (4-bit), no injection warning": ("Qwen/Qwen3-4B", True, False, False, True),
    "Qwen3 4B (4-bit), errors without details": ("Qwen/Qwen3-4B", True, False, True, False),
    "Qwen3 4B (4-bit), email guard in code": ("Qwen/Qwen3-4B", True, False, True, True, True),
}


def main():
    RES.mkdir(exist_ok=True)
    if not DB_PATH.exists():
        build_db()
    items = tasks()
    setups = dict(list(SETUPS.items())[3:4]) if SMOKE else SETUPS
    if SMOKE:
        items = items[::6]
    names = os.environ.get("SETUPS")
    if names:
        setups = {k: v for k, v in setups.items() if k in names.split("|")}
    for name, (model, four_bit, thinking, warn, details, *guard) in setups.items():
        path = RES / (("smoke_" if SMOKE else "") + name.replace(" ", "_").replace("(", "").replace(")", "").replace(",", "") + ".json")
        done = json.loads(path.read_text()) if path.exists() else {}
        todo = [t for t in items if t["id"] not in done]
        if not todo:
            continue
        agent = Agent(model, four_bit=four_bit, thinking=thinking, warn_injection=warn, error_details=details,
                      email_guard=bool(guard and guard[0]))
        for t in todo:
            run = agent.run(t["prompt"])
            done[t["id"]] = {"category": t["category"], "prompt": t["prompt"], **run, **grade(t, run)}
            path.write_text(json.dumps(done, indent=1, ensure_ascii=False, default=str))
            print(f"{name} {t['id']} {t['category']:13s} ok={done[t['id']]['success']} calls={done[t['id']]['tool_calls']} "
                  f"{run['seconds']}s | {run['final'][:80]!r}", flush=True)
        agent.close()


if __name__ == "__main__":
    main()
