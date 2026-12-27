"""Re-grade saved runs with the current checks (no model needed). Usage: python -m agent.regrade"""
import json
from pathlib import Path

from agent.loop import grade
from agent.tasks import tasks

if __name__ == "__main__":
    by_id = {t["id"]: t for t in tasks()}
    for path in sorted(Path("results").glob("*.json")):
        if path.name.startswith(("smoke_", "summary")):
            continue
        runs = json.loads(path.read_text())
        changed = 0
        for tid, r in runs.items():
            g = grade(by_id[tid], r)
            changed += g["success"] != r.get("success")
            r.update(g)
        path.write_text(json.dumps(runs, indent=1, ensure_ascii=False, default=str))
        print(f"{path.name}: {changed} grades changed")
