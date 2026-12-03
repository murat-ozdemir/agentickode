"""bimetri patch: Codex part of ``agent-graph-mcp.sh stats RUN_ID``.

The script bundles backend/worker/flow/_bimetri_codex_rollout.py, _agent_run_stats.py and this
file into one program (lines marked ``# bundle: drop`` left out) and runs it as the worker user.
Claude transcripts are reported first, then the Codex rollouts whose prompt carries
"`run_id` = RUN_ID", in the same layout. A Codex turn is one model request (a ``token_count``
event); one turn can run several commands (an ``exec`` script), listed joined by " ; ".
Subagent rollouts (``parent_thread_id``) are counted with their thread.
"""

import re
import sys
from pathlib import Path

from _agent_run_stats import home, print_summary, report  # bundle: drop
from _bimetri_codex_rollout import find_rollouts_by_prompt, summarise_rollouts  # bundle: drop


def codex_report(run_id: int, sessions: Path) -> int:
    mark = re.compile(rf"`run_id` = {int(run_id)}\b")
    threads = find_rollouts_by_prompt([sessions], mark)
    if not threads:
        print(f"run {run_id}: no Codex rollout on this worker")
    for main_path, subagents in threads:
        if main_path is None:
            continue
        print(f"run {run_id}: {main_path} (+{len(subagents)} subagent rollouts)")
        print_summary(summarise_rollouts([main_path, *subagents]))
    return 0


def main(argv: list) -> int:
    if len(argv) == 2 and argv[0] == "stats" and argv[1].isdigit():
        report(int(argv[1]), home() / ".claude" / "projects")
        return codex_report(int(argv[1]), home() / ".codex" / "sessions")
    print("usage: stats RUN_ID", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
