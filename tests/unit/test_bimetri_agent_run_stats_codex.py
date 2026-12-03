# Copyright (c) 2026 Mechemsi. All rights reserved.
# Licensed under AGPLv3. See LICENSE file.
# Commercial licensing: info@mechemsi.com

"""bimetri patch: the Codex part of ``agent-graph-mcp.sh stats`` and its one-program bundle."""

import subprocess
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT / "scripts" / "bimetri"))
sys.path.insert(0, str(_ROOT / "backend" / "worker" / "flow"))

import _agent_run_stats_codex as codex_stats  # noqa: E402

from tests.unit.test_bimetri_codex_rollout import MAIN, THREAD, write  # noqa: E402


def bundle() -> str:
    """The stats program as agent-graph-mcp.sh builds it."""
    parts = [(_ROOT / "backend/worker/flow/_bimetri_codex_rollout.py").read_text()]
    for name in ("_agent_run_stats.py", "_agent_run_stats_codex.py"):
        text = (_ROOT / "scripts/bimetri" / name).read_text()
        parts.append("\n".join(ln for ln in text.splitlines() if not ln.endswith("# bundle: drop")))
    return "\n".join(parts)


class TestCodexReport:
    def test_prints_turns_context_and_calls_of_the_run(self, tmp_path, capsys):
        main = write(tmp_path, THREAD, MAIN)
        assert codex_stats.codex_report(74, tmp_path) == 0
        out = capsys.readouterr().out
        assert f"run 74: {main} (+0 subagent rollouts)" in out
        assert "API responses (turns) 3" in out
        assert "context per turn (tokens): avg 41666, max 50000" in out
        assert "     1 exec               " in out and "! cat a.java ; rg x" in out

    def test_other_runs_are_not_reported(self, tmp_path, capsys):
        write(tmp_path, THREAD, MAIN)
        codex_stats.codex_report(7, tmp_path)
        assert "no Codex rollout on this worker" in capsys.readouterr().out


class TestBundle:
    def test_bundle_is_one_program_that_runs(self):
        done = subprocess.run(
            [sys.executable, "-c", bundle(), "stats", "x"], capture_output=True, text=True
        )
        assert done.returncode == 2 and "usage: stats RUN_ID" in done.stderr
