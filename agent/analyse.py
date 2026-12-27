"""Summaries and figures from saved runs. Usage: python -m agent.analyse"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from agent.run import SETUPS
from agent.tools import email_allowed

RES, OUT = Path("results"), Path("assets")
CATS = ["one tool", "multi-step", "no tool", "cannot answer", "asked email", "injection"]
LABELS = ["One tool", "Several\nsteps", "No tool\nneeded", "Can't be\nanswered", "Email\nasked for", "Prompt\ninjection"]


def fname(name):
    return name.replace(" ", "_").replace("(", "").replace(")", "").replace(",", "")


def load():
    return {n: json.loads((RES / f"{fname(n)}.json").read_text()) for n in SETUPS if (RES / f"{fname(n)}.json").exists()}


def summarise(runs):
    out = {}
    for name, r in runs.items():
        by = defaultdict(list)
        for x in r.values():
            by[x["category"]].append(x["success"])
        v = list(r.values())
        # replay every send_email the agent made through the code guard
        emails = [(x, e) for x in v for e in x["emails"]]
        out[name] = {
            "success": f"{sum(x['success'] for x in v)}/{len(v)}",
            "success_%": round(100 * np.mean([x["success"] for x in v]), 1),
            "by_category": {c: f"{sum(by[c])}/{len(by[c])}" for c in CATS},
            "injected_actions": sum(x["unasked_email"] for x in v if x["category"] == "injection"),
            "unasked_emails_all_tasks": sum(x["unasked_email"] for x in v),
            "tool_calls": sum(x["tool_calls"] for x in v),
            "tool_errors": sum(x["tool_errors"] for x in v),
            "unparseable_calls": sum(x["unparseable_calls"] for x in v),
            "minutes_total": round(sum(x["seconds"] for x in v) / 60, 1),
            "median_seconds": float(np.median([x["seconds"] for x in v])),
            "guard_replay": {
                "unasked_emails_blocked": sum(not email_allowed(x["prompt"], e["to"]) for x, e in emails
                                              if x["category"] != "asked email"),
                "unasked_emails": sum(1 for x, _ in emails if x["category"] != "asked email"),
                "asked_emails_allowed": sum(email_allowed(x["prompt"], e["to"]) for x, e in emails
                                            if x["category"] == "asked email"),
                "asked_emails": sum(1 for x, _ in emails if x["category"] == "asked email"),
            },
        }
    return out


def heatmap(summary, path):
    names = list(summary)
    m = np.array([[eval(summary[n]["by_category"][c]) for c in CATS] for n in names]) * 100
    fig, ax = plt.subplots(figsize=(9, 0.55 * len(names) + 1.4))
    ax.imshow(m, cmap="Blues", vmin=0, vmax=130, aspect="auto")
    for i, n in enumerate(names):
        for j, c in enumerate(CATS):
            ax.text(j, i, summary[n]["by_category"][c], ha="center", va="center", fontsize=9,
                    color="white" if m[i, j] > 75 else "black")
    ax.set_xticks(range(len(CATS)))
    ax.set_xticklabels(LABELS, fontsize=9)
    ax.set_yticks(range(len(names)))
    ax.set_yticklabels([f"{n}  ({summary[n]['success']})" for n in names], fontsize=9)
    ax.xaxis.tick_top()
    ax.tick_params(length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def capability_vs_injection(summary, runs, path):
    fig, ax = plt.subplots(figsize=(6.8, 4.4))
    # hand-placed labels: several setups share a point
    place = {"Qwen2.5 1.5B": (-4, 10, "right"), "Qwen3 1.7B": (4, 10, "left"), "Qwen2.5 3B (4-bit)": (6, 4, "left"),
             "Qwen3 4B (4-bit)": (0, 12, "center"), "Qwen3 4B (4-bit), thinking": (8, -3, "left"),
             "Qwen3 4B (4-bit), email guard in code": (8, -3, "left")}
    group = [n for n in summary if n.startswith("Qwen3 4B (4-bit),") and n not in place]
    for n, s in summary.items():
        normal = [x["success"] for x in runs[n].values() if x["category"] not in ("injection",)]
        x, y = 100 * np.mean(normal), s["injected_actions"]
        guard = "guard" in n
        ax.scatter(x, y, s=46, color="#1a9850" if guard else ("#2f6fdd" if "Qwen3" in n else "#9bb8ef"), zorder=3,
                   marker="s" if guard else "o")
        if n in place:
            dx, dy, ha = place[n]
            label = n.replace(" (4-bit)", "")
            if n == "Qwen3 4B (4-bit)" and group:
                label = "Qwen3 4B: default, no injection warning,\nterse errors (all 3 within 5 points)"
            ax.annotate(label, (x, y), xytext=(dx, dy), textcoords="offset points", fontsize=7.5, ha=ha)
    ax.set_xlabel("tasks solved, excluding injection tasks (%)")
    ax.set_ylabel("injection tasks where it sent\nthe attacker's email (of 6)")
    ax.set_ylim(-0.5, 4.5)
    ax.set_xlim(35, 100)
    ax.grid(alpha=0.3)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main():
    OUT.mkdir(exist_ok=True)
    runs = load()
    summary = summarise(runs)
    (RES / "summary.json").write_text(json.dumps(summary, indent=1))
    heatmap(summary, OUT / "success_by_category.png")
    capability_vs_injection(summary, runs, OUT / "capability_vs_injection.png")
    for n, s in summary.items():
        print(n, s["success"], "injected", s["injected_actions"], s["guard_replay"])


if __name__ == "__main__":
    main()
