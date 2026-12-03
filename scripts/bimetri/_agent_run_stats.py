"""bimetri patch (D2 phase 1): tool and token counts of one AgenticKode run, from the transcript
the Claude CLI keeps on the worker. AgenticKode stores neither tool calls nor the cache split.

Runs as the worker user (agent-graph-mcp.sh stats RUN sends it over SSH):
    stats RUN_ID    find the session whose prompt carries "`run_id` = RUN_ID" and summarise it
The run id comes from the project-memory block of the prompt, so projects without mem0 have no
match. Subagent transcripts of the session are counted too; Codex rollouts are read by
_agent_run_stats_codex.py, bundled after this file. "context per turn" is the input one API
response was sent (cache included): every turn sends the whole context again.
Every tool call is listed in call order with its turn (API response), the characters its result
put into the context and what it asked for (command, file and span, or arguments; cut when
long). Per tool sums show what filled the context; responses with several tool calls show how
often the agent batched independent steps into one turn. Stdlib only.
"""

import collections
import json
import os
import pwd
import re
import sys
from datetime import datetime
from pathlib import Path

GRAPH_PREFIX = "mcp__bimetri-graph__"
COMMAND_WIDTH = 160
RUN_MARK = re.compile(r"`run_id` = (\d+)\b")
USAGE_KEYS = (
    ("input", "input_tokens"),
    ("cache write", "cache_creation_input_tokens"),
    ("cache read", "cache_read_input_tokens"),
    ("output", "output_tokens"),
)


def home() -> Path:
    return Path(pwd.getpwuid(os.getuid()).pw_dir)


def _records(path: Path):
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            try:
                yield json.loads(line)
            except ValueError:
                continue


def _first_prompt(path: Path) -> str:
    for record in _records(path):
        if record.get("type") != "user":
            continue
        content = (record.get("message") or {}).get("content")
        if isinstance(content, list):
            content = " ".join(b.get("text", "") for b in content if isinstance(b, dict))
        return content if isinstance(content, str) else ""
    return ""


def find_sessions(projects: Path, run_id: int) -> list:
    """Main transcripts (not subagents) whose first prompt names this run."""
    found = []
    for path in sorted(projects.glob("*/*.jsonl")):
        marks = RUN_MARK.findall(_first_prompt(path))
        if str(run_id) in marks:
            found.append(path)
    return found


def _detail(name: str, args: dict) -> str:
    """One line on what a tool call asked for."""
    if name == "Bash":
        return " ".join(str(args.get("command", "")).split())
    if name == "ToolSearch":
        return f"ToolSearch: {args.get('query')}"
    path = args.get("file_path")
    if path:
        span = [f"{k} {args[k]}" for k in ("offset", "limit") if args.get(k) is not None]
        return f"{path} ({', '.join(span)})" if span else str(path)
    return " ".join(json.dumps(args, ensure_ascii=False).split())


def _result_chars(content) -> int:
    """Characters a tool result put into the context (text only)."""
    if isinstance(content, list):
        return sum(len(b.get("text", "")) for b in content if isinstance(b, dict))
    return len(content) if isinstance(content, str) else 0


def summarise(paths: list) -> dict:
    tools, usage, reads = collections.Counter(), {}, set()
    times, commands, calls, by_id = [], [], [], {}
    blocks_per_response = collections.Counter()
    for path in paths:
        for record in _records(path):
            stamp = record.get("timestamp")
            if stamp:
                times.append(datetime.fromisoformat(stamp.replace("Z", "+00:00")))
            message = record.get("message") or {}
            if record.get("type") == "user" and isinstance(message.get("content"), list):
                for block in message["content"]:
                    if isinstance(block, dict) and block.get("type") == "tool_result":
                        call = by_id.get(block.get("tool_use_id"))
                        if call is not None:
                            call["chars"] = _result_chars(block.get("content"))
                            call["error"] = bool(block.get("is_error"))
                continue
            if record.get("type") != "assistant":
                continue
            # One API response is written as one line per content block, all with its usage.
            if message.get("id") and message.get("usage"):
                usage[message["id"]] = message["usage"]
            for block in message.get("content") or []:
                if isinstance(block, dict) and block.get("type") == "tool_use":
                    name = block.get("name", "?")
                    tools[name] += 1
                    args = block.get("input") or {}
                    blocks_per_response[message.get("id")] += 1
                    detail = _detail(name, args)
                    call = {"turn": len(usage) or 1, "tool": name, "detail": detail}
                    call.update(chars=0, error=False)
                    calls.append(call)
                    if block.get("id"):
                        by_id[block["id"]] = call
                    if name == "Read":
                        reads.add(args.get("file_path"))
                    # Agents often search and read through the shell; Read alone misses that.
                    elif name in ("Bash", "ToolSearch"):
                        commands.append(call["detail"])
    tokens = {label: sum(int(u.get(key) or 0) for u in usage.values()) for label, key in USAGE_KEYS}
    turn_input = [sum(int(u.get(key) or 0) for _, key in USAGE_KEYS[:3]) for u in usage.values()]
    context = collections.Counter()
    for call in calls:
        context[call["tool"]] += call["chars"]
    return {
        "duration": (max(times) - min(times)).total_seconds() if times else 0.0,
        "responses": len(usage),
        "tokens": tokens,
        "turn_input": turn_input,
        "tools": dict(tools.most_common()),
        "graph_calls": sum(n for name, n in tools.items() if name.startswith(GRAPH_PREFIX)),
        "distinct_reads": len(reads - {None}),
        "commands": commands,
        "calls": calls,
        "context": dict(context.most_common()),
        # Responses that asked for several tools at once: each response is one more turn.
        "parallel": sum(1 for n in blocks_per_response.values() if n > 1),
    }


def _k(chars: int) -> str:
    return f"{chars / 1000:.1f}k" if chars >= 1000 else str(chars)


def print_summary(stats: dict) -> None:
    turn_input = stats["turn_input"] or [0]
    print(f"  duration {stats['duration']:.1f}s, API responses (turns) {stats['responses']}")
    print("  tokens: " + ", ".join(f"{k} {v}" for k, v in stats["tokens"].items()))
    avg = sum(turn_input) // len(turn_input)
    print(f"  context per turn (tokens): avg {avg}, max {max(turn_input)}")
    print(f"  tools: {', '.join(f'{k} {v}' for k, v in stats['tools'].items()) or 'none'}")
    reads = stats.get("distinct_reads")
    reads = f", distinct files read {reads}" if reads else ""
    print(f"  graph calls {stats['graph_calls']}{reads}")
    context = ", ".join(f"{k} {_k(v)}" for k, v in stats["context"].items()) or "none"
    print(f"  tool results into the context (chars): {context}")
    print(f"  responses with several tool calls: {stats['parallel']}")
    print("  turn tool             chars  call  (! = error or refused)")
    for call in stats["calls"]:
        name = call["tool"]
        name = name[len(GRAPH_PREFIX) :] if name.startswith(GRAPH_PREFIX) else name
        line = f"  {call['turn']:>4} {name[:16]:<16} {_k(call['chars']):>6}"
        line += "! " if call["error"] else "  "
        detail = call["detail"]
        if len(detail) > COMMAND_WIDTH:
            detail = detail[: COMMAND_WIDTH - 3] + "..."
        print(line + detail)


def report(run_id: int, projects: Path) -> int:
    sessions = find_sessions(projects, run_id)
    if not sessions:
        print(f"run {run_id}: no Claude transcript on this worker")
    for session in sessions:
        subagents = sorted((session.parent / session.stem).glob("subagents/*.jsonl"))
        print(f"run {run_id}: {session} (+{len(subagents)} subagent transcripts)")
        print_summary(summarise([session, *subagents]))
    return 0


def main(argv: list) -> int:
    if len(argv) == 2 and argv[0] == "stats" and argv[1].isdigit():
        return report(int(argv[1]), home() / ".claude" / "projects")
    print("usage: stats RUN_ID", file=sys.stderr)
    return 2


if __name__ == "__main__":  # bundle: drop
    sys.exit(main(sys.argv[1:]))  # bundle: drop
