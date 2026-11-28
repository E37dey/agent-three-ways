r"""Chart of the live run: context, model calls and cost per approach, in light and dark.

Panels are stacked so the text stays readable when GitHub shrinks the image on a phone.

Reads report/results-live-2.json and writes report/live_by_approach-{light,dark}.png.
Three small panels share the same rows, so each measure keeps its own scale (no dual axis).
Colors: the first three slots of the dataviz reference palette, validated all-pairs in both
modes. The light aqua is below 3:1 on the light surface, so every bar carries its value.

    .venv\Scripts\python report\make_live_chart.py
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
SRC = HERE / "results-live-2.json"

ORDER = [("mcp_tools", "MCP tools"), ("skill", "Agent Skill"), ("code_exec", "Agent-written code")]
THEMES = {
    "light": {"surface": "#fcfcfb", "ink": "#0b0b0b", "ink2": "#52514e", "muted": "#898781", "base": "#c3c2b7",
              "series": ["#2a78d6", "#eb6834", "#1baf7a"]},
    "dark": {"surface": "#1a1a19", "ink": "#f0efec", "ink2": "#c3c2b7", "muted": "#898781", "base": "#383835",
             "series": ["#3987e5", "#d95926", "#199e70"]},
}
PANELS = [
    ("peak", "Context at the largest call", "tokens, average", lambda v: f"{v:,.0f}"),
    ("rounds", "Model calls per question", "average", lambda v: f"{v:.1f}"),
    ("cost", "Cost per question", "USD, actual", lambda v: f"${v:.3f}"),
]


def summary() -> tuple[dict[str, dict[str, float]], int, int, float]:
    d = json.loads(SRC.read_text(encoding="utf-8"))["results"]
    out: dict[str, dict[str, float]] = {}
    for key, _ in ORDER:
        rs = [r for r in d if r["approach"] == key]
        n = len(rs)
        out[key] = {"peak": sum(r["peak_context"] for r in rs) / n, "rounds": sum(r["rounds"] for r in rs) / n,
                    "cost": sum(r["cost_usd"] for r in rs) / n}
    return out, sum(r["passed"] for r in d), len(d), sum(r["cost_usd"] for r in d)


def draw(theme: str) -> Path:
    t = THEMES[theme]
    data, passed, total, spent = summary()
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 12})
    fig, axes = plt.subplots(3, 1, figsize=(7.2, 7.4), dpi=200, facecolor=t["surface"])
    fig.subplots_adjust(left=0.25, right=0.95, top=0.80, bottom=0.03, hspace=0.75)
    fig.text(0.03, 0.965, "Live run on Claude Opus 5.5", color=t["ink"], fontsize=16, fontweight="bold", va="top")
    fig.text(0.03, 0.925, f"15 questions per approach · {passed}/{total} pass the grader · ${spent:.2f} for the whole run",
             color=t["ink2"], fontsize=11.5, va="top")
    rows = list(range(len(ORDER)))[::-1]
    for i, (ax, (metric, title, unit, fmt)) in enumerate(zip(axes, PANELS)):
        ax.set_facecolor(t["surface"])
        vals = [data[k][metric] for k, _ in ORDER]
        top = max(vals) * 1.32
        for y, v, c in zip(rows, vals, t["series"]):
            ax.barh(y, v, height=0.46, color=c, linewidth=0)
            ax.text(v + top * 0.025, y, fmt(v), va="center", ha="left", color=t["ink"], fontsize=12.5)
        ax.set_xlim(0, top)
        ax.set_ylim(-0.6, len(ORDER) - 0.4)
        ax.set_yticks(rows)
        ax.set_yticklabels([name for _, name in ORDER])
        ax.tick_params(axis="y", length=0, colors=t["ink"], labelsize=12.5)
        ax.set_xticks([])
        for s in ("top", "right", "bottom"):
            ax.spines[s].set_visible(False)
        ax.spines["left"].set_color(t["base"])
        ax.set_title(title, loc="left", color=t["ink"], fontsize=13, fontweight="bold", pad=18)
        ax.text(0, 1.035, unit, transform=ax.transAxes, color=t["muted"], fontsize=11, va="bottom")
    out = HERE / f"live_by_approach-{theme}.png"
    fig.savefig(out, facecolor=t["surface"])
    plt.close(fig)
    return out


if __name__ == "__main__":
    for th in THEMES:
        print("wrote", draw(th).name)
