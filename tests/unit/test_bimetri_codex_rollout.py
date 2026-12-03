# Copyright (c) 2026 Mechemsi. All rights reserved.
# Licensed under AGPLv3. See LICENSE file.
# Commercial licensing: info@mechemsi.com

"""bimetri patch: Codex turns and per-turn context from the rollout on the worker."""

import json
import os
import re
import shutil
import subprocess
from unittest.mock import AsyncMock, MagicMock

import pytest

from backend.worker.flow import _bimetri_codex_rollout as rollout
from backend.worker.flow._bimetri_codex_turns import add_turns, brief_command

THREAD = "0f000000-0000-7000-8000-00000000aaaa"  # not a real thread on any machine
CHILD = "0f000000-0000-7000-8000-00000000bbbb"
OTHER = "0f000000-0000-7000-8000-00000000cccc"


def meta(thread, parent=None, stamp="2026-12-03T10:00:00.000Z"):
    payload = {"id": thread, "session_id": parent or thread, "parent_thread_id": parent}
    return {"timestamp": stamp, "type": "session_meta", "payload": payload}


def tokens(context, cached=0, output=10, stamp="2026-12-03T10:00:05.000Z"):
    last = {"input_tokens": context, "cached_input_tokens": cached, "output_tokens": output}
    payload = {"type": "token_count", "info": {"last_token_usage": last}}
    return {"timestamp": stamp, "type": "event_msg", "payload": payload}


def item(**payload):
    return {"timestamp": "2026-12-03T10:00:01.000Z", "type": "response_item", "payload": payload}


def user(text):
    return item(type="message", role="user", content=[{"type": "input_text", "text": text}])


SCRIPT = 'text(await tools.exec_command({cmd:"cat a.java"}));\ntools.exec_command({cmd:"rg x"})'
OUTPUT = '{"exit_code":0} ... {"exit_code":1}'
GRAPH_READ = "mcp__bimetri-graph__graph_read"
TEXT_OUTPUT = [{"type": "input_text", "text": OUTPUT}]
MAIN = [
    meta(THREAD),
    user("# AGENTS.md"),
    user("task\n`run_id` = 74\n"),
    {"type": "event_msg", "payload": {"type": "token_count", "info": None}},  # rate limits only
    item(type="custom_tool_call", name="exec", input=SCRIPT, call_id="c1"),
    tokens(30_000, cached=20_000),
    item(type="custom_tool_call_output", call_id="c1", output=TEXT_OUTPUT),
    item(type="function_call", name=GRAPH_READ, arguments='{"file":"A"}', call_id="c2"),
    tokens(45_000, cached=40_000),
    item(type="function_call_output", call_id="c2", output="12345"),
    tokens(50_000, cached=45_000, stamp="2026-12-03T10:01:00.000Z"),
]


def write(root, thread, lines, day="2026/12/03"):
    folder = root / day
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"rollout-2026-12-03T10-00-00-{thread}.jsonl"
    path.write_text("".join(json.dumps(line) + "\n" for line in lines))
    return path


class TestSummarise:
    def test_one_turn_per_token_count_with_its_context(self, tmp_path):
        stats = rollout.summarise_rollouts([write(tmp_path, THREAD, MAIN)])
        assert stats["responses"] == 3
        assert stats["turn_input"] == [30_000, 45_000, 50_000]
        assert stats["tokens"] == {"input": 125_000, "cached input": 105_000, "output": 30}
        assert stats["duration"] == 60.0

    def test_script_commands_are_one_call_of_one_turn(self, tmp_path):
        stats = rollout.summarise_rollouts([write(tmp_path, THREAD, MAIN)])
        first, second = stats["calls"]
        assert first["turn"] == 1 and first["detail"] == "cat a.java ; rg x"
        assert first["chars"] == len(OUTPUT) and first["error"]  # one command exited 1
        assert second["turn"] == 2 and second["chars"] == 5 and not second["error"]
        assert stats["tools"]["exec_command"] == 2
        assert stats["graph_calls"] == 1
        assert stats["parallel"] == 1

    @pytest.mark.skipif(shutil.which("zstd") is None, reason="no zstd")
    def test_reads_compressed_rollouts(self, tmp_path):
        path = write(tmp_path, THREAD, MAIN)
        subprocess.run(["zstd", "-q", "--rm", str(path)], check=True)
        stats = rollout.summarise_rollouts([path.with_name(path.name + ".zst")])
        assert stats["responses"] == 3


class TestFind:
    def test_subagents_by_parent_thread_on_the_same_and_next_day(self, tmp_path):
        write(tmp_path, THREAD, MAIN)
        write(tmp_path, CHILD, [meta(CHILD, THREAD), tokens(8_000)], day="2026/12/04")
        write(tmp_path, OTHER, [meta(OTHER), tokens(1)])  # another thread
        main, subagents = rollout.find_rollouts([str(tmp_path)], THREAD)
        assert main.name.endswith(f"{THREAD}.jsonl")
        assert [p.name for p in subagents] == [f"rollout-2026-12-03T10-00-00-{CHILD}.jsonl"]

    def test_brief_has_turns_context_and_subagent_cost(self, tmp_path):
        write(tmp_path, THREAD, MAIN)
        write(tmp_path, CHILD, [meta(CHILD, THREAD), tokens(8_000), tokens(9_000)])
        assert rollout.brief([str(tmp_path)], THREAD) == {
            "turns": 3,
            "turn_input_max": 50_000,
            "turn_input_avg": 41_667,
            "subagents": 1,
            "subagent_turns": 2,
            "subagent_input_tokens": 17_000,
        }

    def test_no_rollout_no_brief(self, tmp_path):
        assert rollout.brief([str(tmp_path)], THREAD) == {}

    def test_by_prompt_skips_agents_md_and_subagents(self, tmp_path):
        write(tmp_path, THREAD, MAIN)
        write(tmp_path, CHILD, [meta(CHILD, THREAD), user("`run_id` = 74")])
        found = rollout.find_rollouts_by_prompt([str(tmp_path)], re.compile(r"`run_id` = 74\b"))
        assert len(found) == 1 and found[0][0].name.endswith(f"{THREAD}.jsonl")


class TestAddTurns:
    def test_command_runs_the_module_on_the_worker(self, tmp_path):
        write(tmp_path / ".codex" / "sessions", THREAD, MAIN)
        env = {**os.environ, "HOME": str(tmp_path)}
        done = subprocess.run(
            ["bash", "-c", brief_command(THREAD)], capture_output=True, text=True, env=env
        )
        assert json.loads(done.stdout.splitlines()[-1])["turns"] == 3, done.stderr

    async def test_replaces_the_estimated_turns(self):
        adapter = MagicMock()
        reply = ('{"turns": 3, "subagents": 0}\n', "", 0)
        adapter._ssh.run_command = AsyncMock(return_value=reply)
        usage = {"codex_thread": THREAD, "turns": 9}
        await add_turns(adapter, usage)
        assert usage["turns"] == 3 and usage["subagents"] == 0

    async def test_keeps_the_estimate_when_unreachable_or_not_codex(self):
        adapter = MagicMock()
        adapter._ssh.run_command = AsyncMock(side_effect=OSError("down"))
        usage = {"codex_thread": THREAD, "turns": 9}
        await add_turns(adapter, usage)
        assert usage == {"codex_thread": THREAD, "turns": 9}
        claude = {"turns": 4}
        await add_turns(adapter, claude)
        await add_turns(adapter, {"codex_thread": "x; rm -rf /"})
        assert adapter._ssh.run_command.await_count == 1
