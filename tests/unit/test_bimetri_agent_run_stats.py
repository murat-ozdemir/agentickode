# Copyright (c) 2026 Mechemsi. All rights reserved.
# Licensed under AGPLv3. See LICENSE file.
# Commercial licensing: info@mechemsi.com

"""bimetri patch (D2 phase 1): tool and token counts of a run from its Claude transcript."""

import json
import subprocess
import sys
from pathlib import Path

_DIR = Path(__file__).resolve().parents[2] / "scripts" / "bimetri"
sys.path.insert(0, str(_DIR))

import _agent_run_stats as stats  # noqa: E402


def prompt(text, stamp="2026-11-10T10:00:00.000Z"):
    return {"type": "user", "timestamp": stamp, "message": {"role": "user", "content": text}}


def reply(msg_id, blocks, stamp, usage=None):
    usage = usage or {
        "input_tokens": 10,
        "cache_creation_input_tokens": 100,
        "cache_read_input_tokens": 1000,
        "output_tokens": 5,
    }
    message = {"id": msg_id, "content": blocks, "usage": usage}
    return {"type": "assistant", "timestamp": stamp, "message": message}


def tool(name, tool_id=None, **kwargs):
    block = {"type": "tool_use", "name": name, "input": kwargs}
    if tool_id:
        block["id"] = tool_id
    return block


def result(tool_id, content, error=False):
    block = {"type": "tool_result", "tool_use_id": tool_id, "content": content, "is_error": error}
    return {"type": "user", "message": {"role": "user", "content": [block]}}


def write(path, records):
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps(r) for r in records] + ["not json"]
    path.write_text("\n".join(lines) + "\n")
    return path


def run_prompt(run_id):
    return f"Task...\n## Project memory (mem0)\n`run_id` = {run_id}, search with it."


class TestFindSessions:
    def test_matches_the_exact_run_id(self, tmp_path):
        hit = write(tmp_path / "p" / "a.jsonl", [prompt(run_prompt(74))])
        write(tmp_path / "p" / "b.jsonl", [prompt(run_prompt(740))])
        write(tmp_path / "q" / "c.jsonl", [prompt(run_prompt(7))])
        assert stats.find_sessions(tmp_path, 74) == [hit]

    def test_reads_the_prompt_from_content_blocks(self, tmp_path):
        record = prompt([{"type": "text", "text": run_prompt(9)}])
        hit = write(tmp_path / "p" / "a.jsonl", [record])
        assert stats.find_sessions(tmp_path, 9) == [hit]

    def test_only_the_first_prompt_counts(self, tmp_path):
        write(tmp_path / "p" / "a.jsonl", [prompt("other task"), prompt(run_prompt(9))])
        assert stats.find_sessions(tmp_path, 9) == []

    def test_subagent_transcripts_are_not_sessions(self, tmp_path):
        write(tmp_path / "p" / "s" / "subagents" / "x.jsonl", [prompt(run_prompt(9))])
        assert stats.find_sessions(tmp_path, 9) == []


class TestSummarise:
    def test_counts_tools_and_dedupes_usage_per_response(self, tmp_path):
        path = write(
            tmp_path / "a.jsonl",
            [
                prompt(run_prompt(1)),
                # Same response written as two lines, one per content block.
                reply("m1", [tool("Grep", pattern="x")], "2026-11-10T10:00:02.000Z"),
                reply("m1", [tool("Read", file_path="/a.java")], "2026-11-10T10:00:02.500Z"),
                reply("m2", [tool("mcp__bimetri-graph__query")], "2026-11-10T10:00:10.000Z"),
                reply("m3", [tool("Read", file_path="/a.java")], "2026-11-10T10:00:20.000Z"),
                reply("m4", [{"type": "text", "text": "done"}], "2026-11-10T10:01:00.000Z"),
            ],
        )
        result = stats.summarise([path])
        assert result["responses"] == 4
        assert result["tokens"] == {
            "input": 40,
            "cache write": 400,
            "cache read": 4000,
            "output": 20,
        }
        assert result["turn_input"] == [1110] * 4  # input + cache write + cache read
        assert result["tools"] == {"Read": 2, "Grep": 1, "mcp__bimetri-graph__query": 1}
        assert result["graph_calls"] == 1
        assert result["distinct_reads"] == 1
        assert result["duration"] == 60.0

    def test_lists_bash_commands_in_order(self, tmp_path):
        path = write(
            tmp_path / "a.jsonl",
            [
                reply(
                    "m1",
                    [tool("Bash", command="grep -rn\n  'Cache<'  src")],
                    "2026-11-10T10:00:01Z",
                ),
                reply("m2", [tool("Bash", command="sed -n 1,20p A.java")], "2026-11-10T10:00:02Z"),
            ],
        )
        commands = stats.summarise([path])["commands"]
        assert commands == ["grep -rn 'Cache<' src", "sed -n 1,20p A.java"]

    def test_lists_tool_search_queries_with_the_commands(self, tmp_path):
        path = write(
            tmp_path / "a.jsonl",
            [
                reply(
                    "m1", [tool("ToolSearch", query="select:graph_query")], "2026-11-10T10:00:01Z"
                ),
                reply("m2", [tool("Bash", command="ls")], "2026-11-10T10:00:02Z"),
            ],
        )
        commands = stats.summarise([path])["commands"]
        assert commands == ["ToolSearch: select:graph_query", "ls"]

    def test_lists_every_call_with_its_turn_and_context_chars(self, tmp_path):
        path = write(
            tmp_path / "a.jsonl",
            [
                prompt(run_prompt(1)),
                # One response with two calls: one turn.
                reply(
                    "m1",
                    [
                        tool("Read", "t1", file_path="/A.java", offset=10, limit=40),
                        tool("Bash", "t2", command="ls  src"),
                    ],
                    "2026-11-10T10:00:01Z",
                ),
                result("t1", "x" * 1500),
                result("t2", [{"type": "text", "text": "abc"}]),
                reply(
                    "m2",
                    [tool("mcp__bimetri-graph__graph_read", "t3", path="A.java")],
                    "2026-11-10T10:00:09Z",
                ),
                result("t3", "refused", error=True),
            ],
        )
        result_ = stats.summarise([path])
        assert [(c["turn"], c["tool"], c["chars"], c["error"]) for c in result_["calls"]] == [
            (1, "Read", 1500, False),
            (1, "Bash", 3, False),
            (2, "mcp__bimetri-graph__graph_read", 7, True),
        ]
        assert result_["calls"][0]["detail"] == "/A.java (offset 10, limit 40)"
        assert result_["calls"][2]["detail"] == '{"path": "A.java"}'
        assert result_["context"] == {"Read": 1500, "mcp__bimetri-graph__graph_read": 7, "Bash": 3}
        assert result_["parallel"] == 1

    def test_empty_transcript(self, tmp_path):
        path = write(tmp_path / "a.jsonl", [])
        result = stats.summarise([path])
        assert result["duration"] == 0.0 and result["tools"] == {} and result["responses"] == 0
        assert result["commands"] == [] and result["calls"] == [] and result["parallel"] == 0


class TestReport:
    def test_includes_subagent_transcripts(self, tmp_path, capsys):
        main = write(
            tmp_path / "p" / "s.jsonl",
            [prompt(run_prompt(5)), reply("m1", [tool("Agent")], "2026-11-10T10:00:01.000Z")],
        )
        write(
            tmp_path / "p" / "s" / "subagents" / "agent-1.jsonl",
            [reply("m2", [tool("mcp__bimetri-graph__q")], "2026-11-10T10:00:30.000Z")],
        )
        assert stats.report(5, tmp_path) == 0
        out = capsys.readouterr().out
        assert f"run 5: {main} (+1 subagent transcripts)" in out
        assert "duration 30.0s, API responses (turns) 2" in out
        assert "context per turn (tokens): avg 1110, max 1110" in out
        assert "graph calls 1" in out

    def test_prints_calls_cut_to_width(self, tmp_path, capsys):
        long = "grep " + "x" * 300
        write(
            tmp_path / "p" / "s.jsonl",
            [
                prompt(run_prompt(5)),
                reply("m1", [tool("Bash", command=long)], "2026-11-10T10:00:01Z"),
            ],
        )
        stats.report(5, tmp_path)
        line = next(ln for ln in capsys.readouterr().out.splitlines() if "grep xxx" in ln)
        assert line.startswith("     1 Bash                  0  grep x")
        assert len(line) == 32 + stats.COMMAND_WIDTH and line.endswith("...")

    def test_says_when_this_worker_did_not_run_it(self, tmp_path, capsys):
        assert stats.report(5, tmp_path) == 0
        assert "no Claude transcript on this worker" in capsys.readouterr().out

    def test_main_rejects_a_bad_run_id(self, capsys):
        assert stats.main(["stats", "x"]) == 2
        assert "usage" in capsys.readouterr().err


class TestShellScript:
    script = _DIR / "agent-graph-mcp.sh"

    def run(self, *args):
        return subprocess.run(["bash", str(self.script), *args], capture_output=True, text=True)

    def test_stats_runs_the_stats_program_as_the_worker_user(self):
        done = self.run("--dry-run", "stats", "74", "h1", "h2")
        assert done.returncode == 0
        expected = (
            "runuser -u coder -- python3 -c <scripts/bimetri/_agent_run_stats_codex.py> stats 74"
        )
        assert done.stdout.count(expected) == 2

    def test_sudo_logs_in_with_the_alias_and_asks_for_the_password_there(self):
        done = self.run("--dry-run", "--sudo", "stats", "363", "agent1-local")
        expected = "ssh -t agent1-local sudo -u coder python3 -c <scripts/bimetri/_agent_run_stats"
        assert done.returncode == 0 and expected in done.stdout and "root@" not in done.stdout
        assert self.run("--dry-run", "--sudo", "mode", "none", "h1").returncode == 2

    def test_stats_needs_a_numeric_run_id(self):
        done = self.run("--dry-run", "stats", "h1")
        assert done.returncode == 2 and "usage" in done.stderr
