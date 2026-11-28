r"""Architecture diagram for the README, in light and dark SVG.

Three lanes (MCP tools, Agent Skill, agent-written code) above one shared MCP server.
Each lane shows what enters the model's context and what stays out. Numbers are the
live-run averages from report/results-live-2.json.

    .venv\Scripts\python docs\make_architecture.py
"""

from __future__ import annotations

import json
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
W, H = 960, 580
FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, Consolas, 'Liberation Mono', monospace"

THEMES = {
    "light": {"bg": "#fcfcfb", "panel": "#ffffff", "ink": "#0b0b0b", "ink2": "#52514e", "muted": "#6f6d68",
              "line": "#c3c2b7", "hair": "#e1e0d9", "series": ["#2a78d6", "#eb6834", "#1baf7a"],
              "tint": ["#eaf2fb", "#fdefe9", "#e8f7f1"], "gov": "#f3f2ee"},
    "dark": {"bg": "#1a1a19", "panel": "#222221", "ink": "#f0efec", "ink2": "#c3c2b7", "muted": "#9b9a94",
             "line": "#4a4a46", "hair": "#2c2c2a", "series": ["#3987e5", "#d95926", "#199e70"],
             "tint": ["#1d2a3a", "#33231c", "#1a2f27"], "gov": "#262625"},
}


def live_peaks() -> list[int]:
    d = json.loads((ROOT / "report" / "results-live-2.json").read_text(encoding="utf-8"))["results"]
    out = []
    for a in ("mcp_tools", "skill", "code_exec"):
        rs = [r for r in d if r["approach"] == a]
        out.append(round(sum(r["peak_context"] for r in rs) / len(rs)))
    return out


LANES = [
    ("A", "MCP tools", ["all 10 tool definitions", "every tool result, in full"], ["nothing"]),
    ("B", "Agent Skill", ["name + description (always)", "SKILL.md body when needed", "script output only"],
     ["script source", "raw rows"]),
    ("C", "Agent-written code", ["the wrappers it opens", "the code it writes", "stdout only"],
     ["raw rows, processed in a local subprocess"]),
]


def t(x, y, s, size=13, fill="", weight=400, anchor="start", family=FONT):
    return (f'<text x="{x}" y="{y}" font-family="{family}" font-size="{size}" font-weight="{weight}" '
            f'fill="{fill}" text-anchor="{anchor}">{escape(s)}</text>')


def svg(theme: str) -> str:
    c = THEMES[theme]
    peaks = live_peaks()
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" '
         f'aria-label="Three approaches, one MCP server. MCP tools put every tool definition and result in the context; '
         f'the Skill loads its instructions on demand and only script output; agent-written code sees only the wrappers '
         f'it opens and its stdout.">',
         f'<rect width="{W}" height="{H}" rx="12" fill="{c["bg"]}"/>',
         '<defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto">'
         f'<path d="M0,0 L10,5 L0,10 z" fill="{c["line"]}"/></marker></defs>']
    # question
    o.append(f'<rect x="330" y="24" width="300" height="44" rx="8" fill="{c["panel"]}" stroke="{c["line"]}"/>')
    o.append(t(480, 51, "15 questions, Hebrew and English", 13, c["ink"], 600, "middle"))
    lane_w, gap, x0, top = 288, 24, 36, 104
    for i, (tag, name, inside, outside) in enumerate(LANES):
        x = x0 + i * (lane_w + gap)
        col, tint = c["series"][i], c["tint"][i]
        o.append(f'<path d="M480,68 L{x + lane_w / 2},{top - 4}" stroke="{c["line"]}" stroke-width="1.5" fill="none" marker-end="url(#arr)"/>')
        o.append(f'<rect x="{x}" y="{top}" width="{lane_w}" height="320" rx="10" fill="{c["panel"]}" stroke="{c["hair"]}"/>')
        o.append(f'<rect x="{x}" y="{top}" width="{lane_w}" height="6" rx="3" fill="{col}"/>')
        o.append(t(x + 18, top + 36, f"{tag}. {name}", 16, c["ink"], 700))
        o.append(t(x + 18, top + 66, "ENTERS THE CONTEXT", 11, c["muted"], 600, family=MONO))
        y = top + 66
        o.append(f'<rect x="{x + 12}" y="{y + 10}" width="{lane_w - 24}" height="{len(inside) * 24 + 12}" rx="6" fill="{tint}"/>')
        for j, s in enumerate(inside):
            o.append(t(x + 24, y + 32 + j * 24, s, 13.5, c["ink"]))
        y = y + len(inside) * 24 + 48
        o.append(t(x + 18, y, "STAYS OUT", 11, c["muted"], 600, family=MONO))
        for j, s in enumerate(outside):
            o.append(t(x + 24, y + 24 + j * 22, s, 13.5, c["ink2"]))
        o.append(f'<line x1="{x + 18}" y1="{top + 252}" x2="{x + lane_w - 18}" y2="{top + 252}" stroke="{c["hair"]}"/>')
        o.append(t(x + 18, top + 282, f"{peaks[i]:,}", 22, c["ink"], 700))
        o.append(t(x + 18, top + 304, "tokens at the largest call, live-run average", 12.5, c["muted"]))
        o.append(f'<path d="M{x + lane_w / 2},{top + 320} L{x + lane_w / 2},{450}" stroke="{c["line"]}" stroke-width="1.5" fill="none" marker-end="url(#arr)"/>')
    # shared server
    o.append(f'<rect x="36" y="454" width="{3 * 288 + 2 * 24}" height="90" rx="10" fill="{c["gov"]}" stroke="{c["line"]}"/>')
    o.append(t(60, 486, "factory-floor-mcp", 16, c["ink"], 700, family=MONO))
    o.append(t(60, 512, "one read-only MCP server, 10 tools · the same masking and audit log for all three", 13.5, c["ink2"]))
    o.append(t(60, 532, "data: synthetic workbook, 8 CNC machines, 86 days", 12.5, c["muted"]))
    o.append("</svg>")
    return "\n".join(o)


if __name__ == "__main__":
    for th in THEMES:
        p = ROOT / "docs" / f"architecture-{th}.svg"
        p.write_text(svg(th), encoding="utf-8")
        print("wrote", p.name)
