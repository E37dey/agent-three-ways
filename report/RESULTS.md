# Results (offline mode)

Generated 2026-11-27 14:41 by `run.py --mode offline` and `report/make_report.py`. Model claude-opus-5-5; prices per MTok as of 2026-11-27: $4.0 input, $20.0 output, $0.2 cache read, $5.0 cache write.

**Token counts: ~ estimate (len/3.5, no API credentials).** Offline mode replays a scripted reference trajectory per question through the real tools; no model was called. Output tokens exclude adaptive thinking, which a live run adds. Pass rate here means the *reference* answers pass the grader, which validates the tools, the trajectories and the grader. It says nothing yet about how often Claude itself gets it right.

## Per approach (15 questions each)

| | A. MCP tools | B. Agent Skill | C. Agent-written code |
|---|---:|---:|---:|
| pass rate | 15/15 | 15/15 | 15/15 |
| model calls (rounds), avg | 2.7 | 3.0 | 4.0 |
| tool calls, avg | 4.7 | 2.1 | 4.0 |
| context at the largest request, avg | ~8,064 | ~1,278 | ~1,304 |
| context at the largest request, peak | ~17,803 | ~1,549 | ~2,007 |
| input tokens summed over all requests, avg | ~13,071 | ~3,001 | ~3,412 |
| input tokens summed over all requests, peak | ~27,737 | ~3,287 | ~4,703 |
| output tokens (no thinking), avg | ~183 | ~116 | ~311 |
| est. cost per question, no cache | $0.0560 | $0.0143 | $0.0199 |
| est. cost per question, ideal cache | $0.0450 | $0.0091 | $0.0132 |
| tool-result data processed outside the context, avg | none: all results enter | ~5,368 | ~5,368 |
| available files never loaded, avg | n/a | ~1,711 | ~2,013 |
| server audit entries (all 15 questions) | 70 | 70 | 70 |

## By task family: context at the largest request (avg tokens) / rounds

| task | A. MCP tools | B. Agent Skill | C. Agent-written code |
|---|---:|---:|---:|
| top downtime + orders | ~17,620 / 4 | ~1,292 / 3 | ~2,002 / 4 |
| OEE of a machine-day | ~2,728 / 2 | ~1,372 / 3 | ~1,001 / 4 |
| stock-out risk | ~2,918 / 2 | ~1,227 / 3 | ~905 / 4 |
| late orders on a line | ~4,026 / 2 | ~1,190 / 3 | ~934 / 4 |

## What entered the context (last request, avg tokens) and what stayed out

**A. MCP tools**: entered: MCP tool results (JSON) ~5,368, tool definitions ~2,268, system prompt ~257, model tool calls (incl. agent code) ~135, user question ~36. Stayed out: raw table rows (aggregated server-side); every tool result enters the context.

**B. Agent Skill**: entered: SKILL.md body (level 2) ~521, tool definitions ~321, skill metadata (level 1) ~153, system prompt ~81, model tool calls (incl. agent code) ~68, script / code stdout ~58, skill references (level 3) ~40, user question ~36. Stayed out: script source, unread references, and the raw tool results the scripts consumed (~5,368 tokens of tool results, ~1,711 tokens of unread files).

**C. Agent-written code**: entered: source files read (wrappers / scripts) ~440, tool definitions ~334, model tool calls (incl. agent code) ~262, system prompt ~121, directory listings ~59, script / code stdout ~52, user question ~36. Stayed out: unread wrapper files, and every tool result the code processed (only its printed output entered the context) (~5,368 tokens of tool results, ~2,013 tokens of unread files).

Definitions: a *request* is one Messages API call. Because the API is stateless, each request re-sends the system prompt, the tool definitions and every earlier message, so *input tokens summed over all requests* is what you pay for without caching. *Ideal cache* assumes each request reads the previous request's prefix from the 5-minute cache and writes only the new tail.

![context by approach](context_by_approach.png)
