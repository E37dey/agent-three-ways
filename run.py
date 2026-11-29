r"""Run the 15 eval questions through the three approaches.

Offline (default, free, no API key needed): replays each approach's scripted
reference trajectory through the REAL tools, measures what would enter the
context window at every model call, and grades the reference answers.

    .venv\Scripts\python run.py --mode offline
    .venv\Scripts\python run.py --mode offline --approach skill --questions q01,q07

Live (paid, real Claude calls; never runs without the flag and credentials):

    .venv\Scripts\python run.py --mode live --i-accept-cost [--max-usd 5]
    .venv\Scripts\python run.py --set holdout ...     the 10 held-out questions instead of the 15

Live mode first makes free count_tokens calls, prints an estimated cost, and
stops if the estimate is above --max-usd. Results go to report/results-live.json
and never overwrite the offline results.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from typing import Any

from approaches.code_exec.harness import CodeExec
from approaches.mcp_tools.harness import McpTools
from approaches.skill.harness import SkillApproach
from common import tokens
from common.factory import utf8_stdout
from common.runner import LiveDriver, OfflineDriver, run_question
from config import MAX_ROUNDS, MODEL, PRICES_AS_OF, PRICES_PER_MTOK, REPORT, cost_usd
from evals.make_ground_truth import load

APPROACHES = {"mcp_tools": McpTools, "skill": SkillApproach, "code_exec": CodeExec}
# Allowance for adaptive-thinking + answer tokens per model call, used only for the live cost estimate.
EST_OUTPUT_PER_ROUND = 1500


def select(args) -> tuple[list[Any], list[dict[str, Any]]]:
    names = list(APPROACHES) if args.approach == "all" else args.approach.split(",")
    unknown = [n for n in names if n not in APPROACHES]
    if unknown:
        sys.exit(f"unknown approach {unknown}; choose from {list(APPROACHES)}")
    qs = load(args.set)
    if args.questions:
        want = set(args.questions.split(","))
        qs = [q for q in qs if q["id"] in want]
    return [APPROACHES[n]() for n in names], qs


def run_all(approaches, qs, driver_factory) -> list[dict[str, Any]]:
    results = []
    for a in approaches:
        for q in qs:
            r = run_question(a, q, driver_factory())
            mark = "PASS" if r["passed"] else "FAIL"
            print(f"  {a.name:<10} {q['id']}  {mark}  rounds={r['rounds']:<2} peak={tokens.fmt(r['peak_context']):>8}  "
                  f"input={tokens.fmt(r['input_tokens_total']):>8}" + (f"  error={r['error']}" if r["error"] else ""))
            results.append(r)
    return results


def meta(mode: str) -> dict[str, Any]:
    return {"mode": mode, "model": MODEL, "token_mode": tokens.mode(), "token_label": tokens.label(),
            "prices_per_mtok": PRICES_PER_MTOK[MODEL], "prices_as_of": PRICES_AS_OF, "max_rounds": MAX_ROUNDS,
            "generated": time.strftime("%Y-%m-%d %H:%M")}


def offline(args) -> int:
    if args.tokens == "estimate":
        tokens.force_estimate()
    approaches, qs = select(args)
    print(f"Offline replay: {len(approaches)} approaches x {len(qs)} questions  [{tokens.label()}]")
    results = run_all(approaches, qs, OfflineDriver)
    out = REPORT / (args.out or ("results.json" if args.set == "main" else f"results-{args.set}.json"))
    REPORT.mkdir(exist_ok=True)
    out.write_text(json.dumps({"meta": {**meta("offline"), "set": args.set}, "results": results}, ensure_ascii=False, indent=1), encoding="utf-8")
    passed = sum(r["passed"] for r in results)
    print(f"\n{passed}/{len(results)} reference answers pass the grader. Saved {out.relative_to(REPORT.parent)}")
    return 0 if passed == len(results) else 1


def live(args) -> int:
    if not args.i_accept_cost:
        print("Refusing: live mode makes paid Claude API calls. Re-run with --i-accept-cost to accept the cost.\n"
              "Use --mode offline for the free replay.")
        return 2
    import anthropic

    approaches, qs = select(args)
    client = anthropic.Anthropic(max_retries=2)  # the SDK resolves credentials itself; we never read them
    # Free preflight: count the first request of each approach. Doubles as the credentials check.
    first: dict[str, int] = {}
    try:
        for a in approaches:
            r = client.messages.count_tokens(model=MODEL, system=[{"type": "text", "text": a.system_prompt()}],
                                             tools=a.tools(), messages=[{"role": "user", "content": qs[0]["text"]}])
            first[a.name] = r.input_tokens
    except TypeError:
        print("Refusing: no Claude API credentials found. Set ANTHROPIC_API_KEY (or run `ant auth login`) and retry.")
        return 3
    except anthropic.AuthenticationError:
        print("Refusing: the Claude API rejected the credentials (401).")
        return 3
    except anthropic.APIConnectionError:
        print("Refusing: cannot reach the Claude API (network).")
        return 3

    # Estimate from the offline replay (rounds and growth), calibrated by the real first-request count.
    tokens.force_estimate()
    est_total = 0.0
    print(f"Estimated cost before running ({MODEL}, prices as of {PRICES_AS_OF}, no caching assumed):")
    for a in approaches:
        sim = [run_question(a, q, OfflineDriver()) for q in qs]
        ratio = first[a.name] / max(1, sim[0]["per_round"][0]["input_tokens"])
        inp = sum(r["input_tokens_total"] for r in sim) * ratio
        out = sum(r["rounds"] for r in sim) * EST_OUTPUT_PER_ROUND
        usd = cost_usd(int(inp), int(out))
        est_total += usd
        print(f"  {a.name:<10} first request {first[a.name]:,} tokens  ~{int(inp):,} input + ~{out:,} output  ~${usd:.2f}")
    print(f"  TOTAL ~${est_total:.2f} (cap --max-usd {args.max_usd:.2f})")
    if est_total > args.max_usd:
        print("Refusing: estimate is above --max-usd.")
        return 4

    tokens._state["mode"] = None  # count again with the API for the context breakdown
    results = run_all(approaches, qs, lambda: LiveDriver(client))
    REPORT.mkdir(exist_ok=True)
    out = REPORT / (args.out or ("results-live.json" if args.set == "main" else f"results-live-{args.set}.json"))
    out.write_text(json.dumps({"meta": {**meta("live"), "set": args.set}, "results": results}, ensure_ascii=False, indent=1, default=str),
                   encoding="utf-8")
    spent = sum(r["cost_usd"] for r in results)
    print(f"\n{sum(r['passed'] for r in results)}/{len(results)} answers pass. Spent ${spent:.2f}. Saved {out}")
    return 0


def main(argv: list[str] | None = None) -> int:
    utf8_stdout()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mode", choices=["offline", "live"], default="offline")
    ap.add_argument("--set", choices=["main", "holdout"], default="main",
                    help="main = the 15 questions of runs 1 and 2; holdout = 10 new questions frozen before any run")
    ap.add_argument("--approach", default="all", help="all, or a comma list of mcp_tools,skill,code_exec")
    ap.add_argument("--questions", default="", help="comma list of question ids, default all in the set")
    ap.add_argument("--tokens", choices=["auto", "estimate"], default="auto",
                    help="offline: auto tries the free count_tokens endpoint, estimate never touches the network")
    ap.add_argument("--out", default="", help="file name under report/")
    ap.add_argument("--i-accept-cost", action="store_true", help="required for --mode live")
    ap.add_argument("--max-usd", type=float, default=5.0, help="live: stop if the estimated cost is above this")
    args = ap.parse_args(argv)
    return offline(args) if args.mode == "offline" else live(args)


if __name__ == "__main__":
    sys.exit(main())
