# Copyright (c) 2026 Mechemsi. All rights reserved.
# Licensed under AGPLv3. See LICENSE file.
# Commercial licensing: info@mechemsi.com

"""bimetri patch: real turn count and per-turn context of a Codex call, read on the worker.

``codex exec --json`` names its thread (``codex_thread`` in the parsed usage); the rollout of
that thread lies in the Codex home of whichever worker user ran it. The backend sends
_bimetri_codex_rollout.py over SSH, runs its ``brief`` there and puts the figures into the usage:
``turns`` (model requests, replacing the tool-item estimate), ``turn_input_max``/``_avg``
(context one request sent) and the subagents' turns and input tokens. Nothing changes when the
rollout is not found or the worker cannot be reached.
"""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

TIMEOUT_SEC = 20
ROOTS = ["/home/*/.codex/sessions", "~/.codex/sessions"]
_SOURCE = Path(__file__).with_name("_bimetri_codex_rollout.py")
_THREAD = re.compile(r"^[0-9a-fA-F-]{8,64}$")
_EOF = "BIMETRI_CODEX_ROLLOUT_EOF"
_MAIN = """
import glob, os, sys
roots = [r for p in {roots!r} for r in sorted(glob.glob(os.path.expanduser(p)))]
print(json.dumps(brief(roots, sys.argv[1])))
"""


def brief_command(thread_id: str) -> str:
    """Shell command printing the ``brief`` JSON of a thread; the module goes in a heredoc."""
    program = _SOURCE.read_text(encoding="utf-8") + _MAIN.format(roots=ROOTS)
    return f"python3 - {thread_id} <<'{_EOF}'\n{program}\n{_EOF}\n"


def merge(usage: dict[str, Any], figures: dict[str, Any]) -> None:
    """Put the rollout figures into the usage; ``turns`` is replaced, zeros are kept."""
    usage.update({k: v for k, v in figures.items() if isinstance(v, int)})


async def add_turns(adapter: Any, usage: dict[str, Any] | None) -> None:
    """Replace a Codex call's estimated ``turns`` with the rollout's; no-op on any failure."""
    thread = (usage or {}).get("codex_thread")
    ssh = getattr(adapter, "_ssh", None)
    if not isinstance(thread, str) or not _THREAD.match(thread) or ssh is None:
        return
    try:
        out, err, _rc = await ssh.run_command(brief_command(thread), timeout=TIMEOUT_SEC)
        lines = [line for line in (out or "").splitlines() if line.startswith("{")]
        figures = json.loads(lines[-1]) if lines else {}
    except Exception:
        logger.warning("Codex rollout of thread %s not read", thread, exc_info=True)
        return
    if not figures:
        logger.info("Codex rollout of thread %s not found on the worker: %s", thread, err)
        return
    merge(usage, figures)
