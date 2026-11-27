r"""Build report/RESULTS.md and report/context_by_approach.png from report/results.json.

    .venv\Scripts\python report\make_report.py [results.json]
"""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path
from statistics import mean
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from approaches.base import CATEGORIES  # noqa: E402

HERE = Path(__file__).resolve().parent
LABELS = {"mcp_tools": "A. MCP tools", "skill": "B. Agent Skill", "code_exec": "C. Agent-written code"}
TASK_LABELS = {"top_downtime": "top downtime + orders", "oee_day": "OEE of a machine-day",
               "stock_risk": "stock-out risk", "late_line": "late orders on a line"}
# Chart groups: at most 8, in fixed categorical order (dataviz reference palette, validated light mode).
GROUPS = [
    ("system prompt + skill metadata", ("system", "skill_metadata"), "#2a78d6"),
    ("tool definitions", ("tool_definitions",), "#eb6834"),
    ("user question", ("user",), "#1baf7a"),
    ("model tool calls + agent code", ("model_calls",), "#eda100"),
    ("MCP tool results (JSON)", ("mcp_result",), "#e87ba4"),
    ("SKILL.md body + references", ("skill_body", "skill_reference"), "#008300"),
    ("script / code stdout", ("script_output",), "#6250d6"),
    ("dir listings + source files read", ("dir_listing", "source_read", "error"), "#e34948"),
]
INK, INK2, GRID, SURFACE = "#0b0b0b", "#52514e", "#e6e5e0", "#fcfcfb"


def fmt(n: float, est: bool) -> str:
    return ("~" if est else "") + f"{round(n):,}"


def last_request(r: dict[str, Any]) -> dict[str, int]:
    return r["per_round"][-1]["context"] if r["per_round"] else {}


def summarize(results: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    by: dict[str, list[dict]] = defaultdict(list)
    for r in results:
        by[r["approach"]].append(r)
    out = {}
    for a, rs in by.items():
        comp = defaultdict(float)
        for r in rs:
            for k, v in last_request(r).items():
                comp[k] += v / len(rs)
        out[a] = {
            "n": len(rs), "pass": sum(r["passed"] for r in rs),
            "rounds": mean(r["rounds"] for r in rs), "tool_calls": mean(r["tool_calls"] for r in rs),
            "peak_avg": mean(r["peak_context"] for r in rs), "peak_max": max(r["peak_context"] for r in rs),
            "input_avg": mean(r["input_tokens_total"] for r in rs), "input_max": max(r["input_tokens_total"] for r in rs),
            "output_avg": mean(r["output_tokens_total"] for r in rs),
            "cost_avg": mean(r["cost_usd"] for r in rs),
            "cost_cache_avg": mean(r["cost_usd_ideal_cache"] or r["cost_usd"] for r in rs),
            "offcontext_avg": mean(r.get("offcontext_tokens", 0) for r in rs),
            "unloaded_avg": mean(r.get("unloaded_tokens", 0) for r in rs),
            "audited": sum(r.get("audited_calls", 0) for r in rs),
            "stayed_out": rs[0].get("stayed_out", ""), "composition": dict(comp),
            "by_task": {t: {"peak": mean(r["peak_context"] for r in rs if r["task"] == t),
                            "input": mean(r["input_tokens_total"] for r in rs if r["task"] == t),
                            "rounds": mean(r["rounds"] for r in rs if r["task"] == t)}
                        for t in TASK_LABELS if any(r["task"] == t for r in rs)},
        }
    return out


def markdown(meta: dict[str, Any], s: dict[str, dict[str, Any]]) -> str:
    est = meta["token_mode"] == "estimate"
    f = lambda n: fmt(n, est)  # noqa: E731
    order = [a for a in LABELS if a in s]
    L = [f"# Results ({meta['mode']} mode)", "",
         f"Generated {meta['generated']} by `run.py --mode {meta['mode']}` and `report/make_report.py`. "
         f"Model {meta['model']}; prices per MTok as of {meta['prices_as_of']}: "
         f"${meta['prices_per_mtok']['input']} input, ${meta['prices_per_mtok']['output']} output, "
         f"${meta['prices_per_mtok']['cache_read']} cache read, ${meta['prices_per_mtok']['cache_write_5m']} cache write.", ""]
    if meta["mode"] == "offline":
        L += [f"**Token counts: {meta['token_label']}.** Offline mode replays a scripted reference trajectory per "
              "question through the real tools; no model was called. Output tokens exclude adaptive thinking, which a "
              "live run adds. Pass rate here means the *reference* answers pass the grader, which validates the tools, "
              "the trajectories and the grader. It says nothing yet about how often Claude itself gets it right.", ""]
    L += ["## Per approach (15 questions each)", "",
          "| | " + " | ".join(LABELS[a] for a in order) + " |", "|---|" + "---:|" * len(order)]
    rows = [
        ("pass rate", lambda x: f"{x['pass']}/{x['n']}"),
        ("model calls (rounds), avg", lambda x: f"{x['rounds']:.1f}"),
        ("tool calls, avg", lambda x: f"{x['tool_calls']:.1f}"),
        ("context at the largest request, avg", lambda x: f(x["peak_avg"])),
        ("context at the largest request, peak", lambda x: f(x["peak_max"])),
        ("input tokens summed over all requests, avg", lambda x: f(x["input_avg"])),
        ("input tokens summed over all requests, peak", lambda x: f(x["input_max"])),
        ("output tokens (no thinking), avg", lambda x: f(x["output_avg"])),
        ("est. cost per question, no cache", lambda x: f"${x['cost_avg']:.4f}"),
        ("est. cost per question, ideal cache", lambda x: f"${x['cost_cache_avg']:.4f}"),
        ("tool-result data processed outside the context, avg", lambda x: f(x["offcontext_avg"]) if x["offcontext_avg"] else "none: all results enter"),
        ("available files never loaded, avg", lambda x: f(x["unloaded_avg"]) if x["unloaded_avg"] else "n/a"),
        ("server audit entries (all 15 questions)", lambda x: str(x["audited"])),
    ]
    for name, fn in rows:
        L.append(f"| {name} | " + " | ".join(fn(s[a]) for a in order) + " |")
    L += ["", "## By task family: context at the largest request (avg tokens) / rounds", "",
          "| task | " + " | ".join(LABELS[a] for a in order) + " |", "|---|" + "---:|" * len(order)]
    for t, tl in TASK_LABELS.items():
        if all(t in s[a]["by_task"] for a in order):
            L.append(f"| {tl} | " + " | ".join(f"{f(s[a]['by_task'][t]['peak'])} / {s[a]['by_task'][t]['rounds']:.0f}"
                                               for a in order) + " |")
    L += ["", "## What entered the context (last request, avg tokens) and what stayed out", ""]
    for a in order:
        comp = {k: v for k, v in sorted(s[a]["composition"].items(), key=lambda kv: -kv[1]) if v >= 0.5}
        L.append(f"**{LABELS[a]}**: entered: " + ", ".join(f"{CATEGORIES.get(k, k)} {f(v)}" for k, v in comp.items())
                 + f". Stayed out: {s[a]['stayed_out']}"
                 + (f" ({f(s[a]['offcontext_avg'])} tokens of tool results, {f(s[a]['unloaded_avg'])} tokens of unread files)."
                    if a != "mcp_tools" else "."))
        L.append("")
    L += ["Definitions: a *request* is one Messages API call. Because the API is stateless, each request re-sends the "
          "system prompt, the tool definitions and every earlier message, so *input tokens summed over all requests* "
          "is what you pay for without caching. *Ideal cache* assumes each request reads the previous request's prefix "
          "from the 5-minute cache and writes only the new tail.", "",
          "![context by approach](context_by_approach.png)", ""]
    return "\n".join(L)


def chart(meta: dict[str, Any], s: dict[str, dict[str, Any]], path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    est = meta["token_mode"] == "estimate"
    order = [a for a in LABELS if a in s][::-1]  # top-to-bottom A, B, C
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": GRID,
                         "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK})
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11, 8.2), gridspec_kw={"height_ratios": [1, 1.25]})
    fig.patch.set_facecolor(SURFACE)
    for ax in (ax1, ax2):
        ax.set_facecolor(SURFACE)
        ax.grid(axis="x", color=GRID, linewidth=0.8)
        ax.set_axisbelow(True)
        for side in ("top", "right", "left"):
            ax.spines[side].set_visible(False)

    # Panel 1: composition of the largest request, averaged over 15 questions.
    for i, a in enumerate(order):
        left = 0.0
        for name, keys, color in GROUPS:
            v = sum(s[a]["composition"].get(k, 0) for k in keys)
            if v <= 0:
                continue
            ax1.barh(i, v, left=left, height=0.6, color=color, edgecolor=SURFACE, linewidth=2, label=name)
            left += v
        ax1.text(left + 150, i, fmt(left, est), va="center", color=INK, fontsize=10)
    ax1.set_yticks(range(len(order)), [LABELS[a] for a in order])
    ax1.set_xlabel("tokens in the largest request (avg of 15 questions)")
    ax1.set_title("What fills the context window, by approach", loc="left", color=INK, fontsize=12, fontweight="bold")
    h, lab = ax1.get_legend_handles_labels()
    uniq = dict(zip(lab, h))
    ax1.legend(uniq.values(), uniq.keys(), loc="lower right", frameon=False, fontsize=8.5, ncol=2)

    # Panel 2: tokens billed per question (sum over requests), by task family. One hue, three steps, labelled.
    tasks = [t for t in TASK_LABELS if all(t in s[a]["by_task"] for a in order)][::-1]
    steps = {"mcp_tools": "#104281", "skill": "#2a78d6", "code_exec": "#86b6ef"}
    hgt = 0.26
    for j, a in enumerate(order[::-1]):
        ys = [k + (1 - j) * hgt for k in range(len(tasks))]
        vals = [s[a]["by_task"][t]["input"] for t in tasks]
        ax2.barh(ys, vals, height=hgt - 0.03, color=steps[a], edgecolor=SURFACE, linewidth=1, label=LABELS[a])
        for y, v in zip(ys, vals):
            ax2.text(v + 150, y, f"{fmt(v, est)}  {LABELS[a][:2]}", va="center", color=INK2, fontsize=8)
    ax2.set_xlim(0, max(s[a]["by_task"][t]["input"] for a in order for t in tasks) * 1.12)
    ax2.set_yticks(range(len(tasks)), [TASK_LABELS[t] for t in tasks])
    ax2.set_xlabel("input tokens summed over all requests of one question (avg), i.e. billed without caching")
    ax2.set_title("Input tokens per question, by task family", loc="left", color=INK, fontsize=12, fontweight="bold")
    ax2.legend(loc="lower right", frameon=False, fontsize=9)

    note = ("Token counts are ESTIMATES (len/3.5), offline replay of reference trajectories, no model calls."
            if est else "Token counts from messages.count_tokens.")
    fig.text(0.01, 0.005, note + f"  Model {meta['model']}.", color=INK2, fontsize=8)
    fig.tight_layout(rect=(0, 0.02, 1, 1))
    fig.savefig(path, dpi=150, facecolor=SURFACE)
    plt.close(fig)


def main(src: str = "results.json") -> None:
    data = json.loads((HERE / src).read_text(encoding="utf-8"))
    s = summarize(data["results"])
    suffix = "" if data["meta"]["mode"] == "offline" else "-live"
    (HERE / f"RESULTS{suffix}.md").write_text(markdown(data["meta"], s), encoding="utf-8")
    (HERE / f"summary{suffix}.json").write_text(json.dumps(s, indent=1, ensure_ascii=False), encoding="utf-8")
    chart(data["meta"], s, HERE / f"context_by_approach{suffix}.png")
    print(f"wrote report/RESULTS{suffix}.md, report/summary{suffix}.json, report/context_by_approach{suffix}.png")


if __name__ == "__main__":
    main(*sys.argv[1:])
