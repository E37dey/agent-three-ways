# Results (offline mode)

Generated 2026-11-28 14:24 by `run.py --mode offline` and `report/make_report.py`. Model claude-opus-5-5; prices per MTok as of 2026-11-27: $4.0 input, $20.0 output, $0.2 cache read, $5.0 cache write.

**Token counts: API-counted (messages.count_tokens, claude-opus-5-5).** Offline mode replays a scripted reference trajectory per question through the real tools; no model was called. Output tokens exclude adaptive thinking, which a live run adds. Pass rate here means the *reference* answers pass the grader, which validates the tools, the trajectories and the grader. It says nothing yet about how often Claude itself gets it right.

## Per approach (15 questions each)

| | A. MCP tools | B. Agent Skill | C. Agent-written code |
|---|---:|---:|---:|
| pass rate | 15/15 | 15/15 | 15/15 |
| model calls (rounds), avg | 2.7 | 3.0 | 4.0 |
| tool calls, avg | 4.7 | 2.1 | 4.0 |
| context at the largest request, avg | 12,968 | 1,607 | 1,773 |
| context at the largest request, peak | 29,214 | 1,932 | 2,771 |
| input tokens summed over all requests, avg | 20,697 | 3,689 | 4,378 |
| input tokens summed over all requests, peak | 44,768 | 4,041 | 6,216 |
| output tokens (no thinking), avg | 342 | 217 | 545 |
| est. cost per question, no cache | $0.0896 | $0.0191 | $0.0284 |
| est. cost per question, ideal cache | $0.0732 | $0.0128 | $0.0203 |
| tool-result data processed outside the context, avg | none: all results enter | 8,870 | 8,870 |
| available files never loaded, avg | n/a | 2,478 | 2,649 |
| server audit entries (all 15 questions) | 70 | 70 | 70 |

## By task family: context at the largest request (avg tokens) / rounds

| task | A. MCP tools | B. Agent Skill | C. Agent-written code |
|---|---:|---:|---:|
| top downtime + orders | 28,932 / 4 | 1,668 / 3 | 2,751 / 4 |
| OEE of a machine-day | 4,125 / 2 | 1,702 / 3 | 1,347 / 4 |
| stock-out risk | 4,484 / 2 | 1,540 / 3 | 1,226 / 4 |
| late orders on a line | 6,096 / 2 | 1,469 / 3 | 1,250 / 4 |

## What entered the context (last request, avg tokens) and what stayed out

**A. MCP tools**: entered: MCP tool results (JSON) 8,870, tool definitions 3,481, system prompt 316, model tool calls (incl. agent code) 236, user question 64. Stayed out: raw table rows (aggregated server-side); every tool result enters the context.

**B. Agent Skill**: entered: SKILL.md body (level 2) 629, tool definitions 385, skill metadata (level 1) 174, model tool calls (incl. agent code) 111, script / code stdout 109, system prompt 85, user question 64, skill references (level 3) 50. Stayed out: script source, unread references, and the raw tool results the scripts consumed (8,870 tokens of tool results, 2,478 tokens of unread files).

**C. Agent-written code**: entered: source files read (wrappers / scripts) 564, model tool calls (incl. agent code) 439, tool definitions 390, system prompt 123, script / code stdout 98, directory listings 95, user question 64. Stayed out: unread wrapper files, and every tool result the code processed (only its printed output entered the context) (8,870 tokens of tool results, 2,649 tokens of unread files).

Definitions: a *request* is one Messages API call. Because the API is stateless, each request re-sends the system prompt, the tool definitions and every earlier message, so *input tokens summed over all requests* is what you pay for without caching. *Ideal cache* assumes each request reads the previous request's prefix from the 5-minute cache and writes only the new tail.

![context by approach](context_by_approach.png)
