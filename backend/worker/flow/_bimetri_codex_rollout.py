# Copyright (c) 2026 Mechemsi. All rights reserved.
# Licensed under AGPLv3. See LICENSE file.
# Commercial licensing: info@mechemsi.com

"""bimetri patch: Codex turns, per-turn context and tool calls from the rollout on the worker.

``codex exec --json`` gives one usage total and no turn count, and one turn can run several
commands (an ``exec`` script). The rollout, ``~/.codex/sessions/YYYY/MM/DD/rollout-<time>-<thread
id>.jsonl[.zst]``, has one ``token_count`` event per model request: one turn, whose
``last_token_usage.input_tokens`` is the context it sent. A subagent's own rollout names its
parent in ``session_meta.parent_thread_id``.

Stdlib only and Python 3.8, as it runs on the worker: the backend sends this file over SSH
(_bimetri_codex_turns.py) and ``agent-graph-mcp.sh stats`` bundles it (names kept apart).
"""

from __future__ import annotations

import collections
import contextlib
import json
import re
import subprocess
from datetime import date, datetime, timedelta
from pathlib import Path

TOOL_ITEMS = ("function_call", "custom_tool_call", "local_shell_call")
_CMD = re.compile(r'\b(?:cmd|command)"?\s*:\s*"((?:[^"\\]|\\.)*)"')
_SCRIPT_TOOL = re.compile(r"\btools\.(\w+)\s*\(")
_EXIT = re.compile(r"(?:exit code|exited with code|exit_code)\W{0,4}(-?\d+)", re.IGNORECASE)


def _text_lines(path: Path):
    if not path.name.endswith(".zst"):
        with open(path, encoding="utf-8", errors="replace") as f:
            yield from f
        return
    try:
        proc = subprocess.Popen(
            ["zstd", "-dc", str(path)], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL
        )
    except OSError:  # no zstd on this machine
        return
    try:
        for raw in proc.stdout:
            yield raw.decode("utf-8", "replace")
    finally:
        proc.kill()
        proc.wait()


def records(path: Path, limit: int = 0):
    for n, line in enumerate(_text_lines(path), 1):
        try:
            record = json.loads(line)
        except ValueError:
            continue
        if isinstance(record, dict):
            yield record
        if n == limit:
            return


def _meta(path: Path) -> dict:
    for record in records(path, limit=1):
        payload = record.get("payload")
        if record.get("type") == "session_meta" and isinstance(payload, dict):
            return payload
    return {}


def find_rollouts(roots: list, thread_id: str) -> tuple:
    """(main rollout, its subagents' rollouts) of a thread; (None, []) when not on this worker."""
    for root in roots:
        main = next(iter(sorted(Path(root).glob(f"*/*/*/rollout-*{thread_id}.jsonl*"))), None)
        if main is None:
            continue
        days = [main.parent]
        try:  # a subagent started after midnight is in the next day's folder
            day = date(*(int(p) for p in main.parent.relative_to(root).parts))
            days.append(Path(root) / (day + timedelta(days=1)).strftime("%Y/%m/%d"))
        except (TypeError, ValueError):
            pass
        threads, subagents = {thread_id}, []
        for path in sorted(p for d in days for p in d.glob("rollout-*.jsonl*") if p != main):
            meta = _meta(path)
            if meta.get("parent_thread_id") in threads or meta.get("session_id") in threads:
                threads.add(meta.get("id"))
                subagents.append(path)
        return main, subagents
    return None, []


def _output_chars(output) -> int:
    if isinstance(output, dict):
        output = output.get("content") or output.get("output")
    if isinstance(output, list):
        return sum(len(b.get("text", "")) for b in output if isinstance(b, dict))
    return len(output) if isinstance(output, str) else 0


def _call(item: dict) -> tuple:
    """(tool name, what it asked for, tools it ran) of one tool item."""
    name = item.get("name") or item.get("type", "?")
    text = item.get("input") or item.get("arguments") or ""
    if item.get("type") == "local_shell_call":
        text = json.dumps((item.get("action") or {}).get("command") or "")
    if not isinstance(text, str):
        text = json.dumps(text, ensure_ascii=False)
    commands = [json.loads(f'"{c}"') for c in _CMD.findall(text)]
    inner = _SCRIPT_TOOL.findall(text) if item.get("type") == "custom_tool_call" else []
    detail = " ; ".join(commands) if commands else text
    return name, " ".join(detail.split()), inner or [name]


def summarise_rollouts(paths: list) -> dict:
    """The rollouts of one thread in the shape _agent_run_stats prints."""
    tools, context, per_turn = collections.Counter(), collections.Counter(), collections.Counter()
    turn_input, calls, by_id, stamps = [], [], {}, []
    tokens = {"input": 0, "cached input": 0, "output": 0}
    for path in paths:
        for record in records(path):
            payload = record.get("payload") if isinstance(record.get("payload"), dict) else {}
            if record.get("timestamp"):
                stamps.append(record["timestamp"])
            kind = payload.get("type")
            info = payload.get("info") if kind == "token_count" else None
            if record.get("type") == "event_msg" and isinstance(info, dict):
                last = info.get("last_token_usage") or {}
                turn_input.append(int(last.get("input_tokens") or 0))
                tokens["input"] += int(last.get("input_tokens") or 0)
                tokens["cached input"] += int(last.get("cached_input_tokens") or 0)
                tokens["output"] += int(last.get("output_tokens") or 0)
            elif record.get("type") == "response_item" and kind in TOOL_ITEMS:
                name, detail, inner = _call(payload)
                tools.update(inner)
                per_turn[len(turn_input) + 1] += len(inner)
                call = {"turn": len(turn_input) + 1, "tool": name, "detail": detail}
                call.update(chars=0, error=False)
                calls.append(call)
                by_id[payload.get("call_id")] = call
            elif record.get("type") == "response_item" and str(kind).endswith("_output"):
                call = by_id.get(payload.get("call_id"))
                if call is not None:
                    call["chars"] = _output_chars(payload.get("output"))
                    codes = _EXIT.findall(json.dumps(payload.get("output")))
                    call["error"] = any(code != "0" for code in codes)
                    context[call["tool"]] += call["chars"]
    return {
        "duration": _seconds(stamps),
        "responses": len(turn_input),
        "tokens": tokens,
        "turn_input": turn_input,
        "tools": dict(tools.most_common()),
        "graph_calls": sum(n for name, n in tools.items() if "graph" in name and "bimetri" in name),
        "calls": calls,
        "context": dict(context.most_common()),
        "parallel": sum(1 for n in per_turn.values() if n > 1),
    }


def _seconds(stamps: list) -> float:
    times = []
    for stamp in (stamps[:1] + stamps[-1:]) if stamps else []:
        with contextlib.suppress(ValueError):  # 3.8 fromisoformat takes 3 or 6 digits only
            times.append(datetime.strptime(str(stamp)[:19], "%Y-%m-%dT%H:%M:%S"))
    return (max(times) - min(times)).total_seconds() if times else 0.0


def brief(roots: list, thread_id: str) -> dict:
    """Turn figures of one Codex call for the invocation metadata; {} when no rollout is found."""
    main, subagents = find_rollouts(roots, thread_id)
    if main is None:
        return {}
    own = summarise_rollouts([main])["turn_input"]
    sub = summarise_rollouts(subagents)["turn_input"]
    if not own:
        return {}
    return {
        "turns": len(own),
        "turn_input_max": max(own),
        "turn_input_avg": round(sum(own) / len(own)),
        "subagents": len(subagents),
        "subagent_turns": len(sub),
        "subagent_input_tokens": sum(sub),
    }


def find_rollouts_by_prompt(roots: list, mark) -> list:
    """(main, subagents) of threads with a user message (after AGENTS.md) matching ``mark``."""
    found = []
    for path in sorted(p for root in roots for p in Path(root).glob("*/*/*/rollout-*.jsonl*")):
        if not _meta(path).get("parent_thread_id"):
            for record in records(path, limit=60):
                payload = record.get("payload") or {}
                text = json.dumps(payload.get("content"), ensure_ascii=False)
                if payload.get("role") == "user" and mark.search(text):
                    found.append(find_rollouts(roots, _meta(path).get("id") or "?"))
                    break
    return found
