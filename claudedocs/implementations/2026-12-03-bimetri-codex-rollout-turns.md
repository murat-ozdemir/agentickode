---
title: "bimetri: Codex turns and per-turn context from the rollout"
status: implemented
date: 2026-12-03
related: [implementations/2026-11-11-bimetri-codex-credits.md, implementations/2026-11-22-bimetri-graph-usage-card.md]
---

# bimetri: Codex turns and per-turn context from the rollout

## What Was Built

- Real turn count of a Codex call in `agent_invocations.metadata_.turns`; before it was tool
  items + 1, wrong once Codex runs several commands in one turn (an `exec` script, "code mode").
- New metadata: `codex_thread`, `turn_input_max`, `turn_input_avg` (context one model request
  sent), `subagents`, `subagent_turns`, `subagent_input_tokens`.
- `agent-graph-mcp.sh stats RUN_ID` reports the run's Codex rollouts next to its Claude
  transcripts, in the same layout; both now print "context per turn (tokens): avg, max".

## Key Files

| File | Purpose |
|------|---------|
| `backend/worker/flow/_bimetri_codex_rollout.py` | Stdlib, Python 3.8 rollout reader: find a thread's rollout and its subagents', summarise turns, tokens and calls, `brief` for the metadata |
| `backend/worker/flow/_bimetri_codex_turns.py` | Sends the reader over SSH (heredoc), merges `brief` into the usage; no-op on any failure |
| `backend/services/adapters/_bimetri_codex.py` | `codex_thread` from the `thread.started` event of `codex exec --json` |
| `backend/worker/flow/executor.py` | Calls `add_turns` after `add_credits`; new `_USAGE_EXTRAS` keys |
| `scripts/bimetri/_agent_run_stats_codex.py` | Codex report; bundled after the reader and `_agent_run_stats.py` |

## How It Works

Rollout: `~/.codex/sessions/YYYY/MM/DD/rollout-<time>-<thread id>.jsonl` (`.jsonl.zst` when
compressed; read with `zstd -dc`). Each line is `{timestamp, type, payload}`.

| Record | Used for |
|--------|----------|
| `event_msg` / `token_count` with `info` | one turn; `info.last_token_usage.input_tokens` = context it sent (`info: null` = rate limits only, skipped) |
| `response_item` `function_call` / `custom_tool_call` (+ `_output`, by `call_id`) | the call list; `cmd`s of an `exec` script joined by " ; "; `exit_code` ≠ 0 = error |
| `session_meta.parent_thread_id` | a subagent's rollout (same or next day's folder) |

The executor runs the reader as root on the worker (`/home/*/.codex/sessions`, `~/.codex/sessions`),
like the graph call log. Thread ids are checked against `[0-9a-fA-F-]` before they reach the shell.

## Notes

- Checked on local rollouts (codex-cli 0.162.1): a 282-turn session averaged 201k context per
  turn (max 445k); its 3 subagents took 111 turns and 9.4M input tokens.
- Codex subagents (`multi_agent`, on by default) run only when the prompt or AGENTS.md asks;
  their turns are counted apart (`subagent_turns`), since they spend quota too.
- No zstd on the worker: compressed rollouts are skipped and `turns` keeps the estimate.
- Workers have zstd and codex-cli 0.163.0. From a laptop with admin keys only:
  `agent-graph-mcp.sh --sudo stats RUN_ID agent1-local ...` (sudo asks for the password there).
- Run 363 (first real check): 13 turns (estimate said 9), 24.5k context per turn. One turn
  searched the tool list for the graph tool, three polled a Maven build every 30 s. The graph
  policy now names `tools.mcp__bimetri_graph__graph_continue` and says to wait once with
  `write_stdin` `yield_time_ms: 300000`: `exec_command` waits 30 s at most, an empty
  `write_stdin` up to the 300 s background limit and returns when the process exits
  (codex-rs `unified_exec`).
