#!/usr/bin/env bash
# agent-graph-mcp.sh — bimetri patch (D2 phase 1-2): local code graph (Graphify) for the workers'
# agent CLIs, served through the graph_continue flow (_graph_flow.py), plus an on/off switch.
#
# From the repo root, as root:
#   scripts/bimetri/agent-graph-mcp.sh install 192.168.20.10 192.168.20.11 192.168.20.12
#   scripts/bimetri/agent-graph-mcp.sh mode graphify 192.168.20.10 192.168.20.11 192.168.20.12
#   scripts/bimetri/agent-graph-mcp.sh update 192.168.20.10 ...
#   scripts/bimetri/agent-graph-mcp.sh stats 74 192.168.20.10 192.168.20.11 192.168.20.12
# install: pinned Graphify venv and the flow server (graph_flow.py) under
#          ~/.local/share/bimetri-graph of the worker user, then a first build of the graph for
#          --repo with timings. Mode stays as it was (none on a new worker).
# mode none|graphify: registers (or removes) the stdio MCP server bimetri-graph for
#          Claude (~/.claude.json, tools loaded up front, startup waits up to 15 s) and Codex
#          (~/.codex/config.toml, 120 s startup timeout), adds (or removes) the graph policy
#          (graph_continue first, capped fallbacks) in ~/.claude/CLAUDE.md and ~/.codex/AGENTS.md,
#          Claude hooks that deny every other tool until graph_continue and keep searches within
#          its grep budget (_agent_graph_gate.py), and turns claude.ai
#          connectors off for Claude on the worker (_agent_graph_config.py). As root it writes
#          (or drops) Codex's managed hook in /etc/codex/hooks.json: no whole reads of large
#          source files, once per file (_codex_read_hook.py; needs codex 0.124.0+, the installed
#          version is printed). Then runs
#          `claude mcp list` inside --repo, where serve can find the clone; that also brings the
#          graph up to date.
# update:  incremental update of the graph for --repo, with timings.
# stats RUN_ID: tool calls (graph calls apart), tokens with the cache split, turns, context per
#          turn and duration of that run's Claude transcript and Codex rollout, which only the
#          worker user can read (_agent_run_stats.py, _agent_run_stats_codex.py).
#          Ask every worker; those that did not run it say so.
# Options: --user <worker user> (default coder), --key <SSH key> (default .ssh/id_ed25519),
#          --repo <clone on the worker> (default /workspaces/Bienport-IoT/platform-backend),
#          --dry-run (print the SSH commands, run nothing),
#          --direct (HOST is an SSH destination that logs in as the worker user, e.g. an
#          ~/.ssh/config alias; no root, --user and --key unused),
#          --sudo (stats only: HOST is an ~/.ssh/config alias of an admin login such as
#          agent1-local; the report runs through sudo -u <worker user>, which asks for that
#          login's password on the worker; --key unused). Safe to run again.
set -euo pipefail
cd "$(dirname "$0")/../.."

worker_user=coder
key=.ssh/id_ed25519
repo=/workspaces/Bienport-IoT/platform-backend
dry_run=0
direct=0
sudo=0
action=""
arg=""
hosts=()
while [ $# -gt 0 ]; do
  case "$1" in
    --user) worker_user=$2; shift 2 ;;
    --key) key=$2; shift 2 ;;
    --repo) repo=$2; shift 2 ;;
    --dry-run) dry_run=1; shift ;;
    --direct) direct=1; shift ;;
    --sudo) sudo=1; shift ;;
    -*) echo "unknown option: $1" >&2; exit 2 ;;
    *)
      if [ -z "$action" ]; then action=$1
      elif { [ "$action" = mode ] || [ "$action" = stats ]; } && [ -z "$arg" ]; then arg=$1
      else hosts+=("$1"); fi
      shift ;;
  esac
done
usage="usage: $0 [--user U] [--key FILE] [--repo PATH] [--dry-run] [--direct] [--sudo] install|update|mode MODE|stats RUN_ID HOST..."
case "$action" in
  install | update) ;;
  mode) case "$arg" in none | graphify) ;; *) echo "$usage" >&2; exit 2 ;; esac ;;
  stats) case "$arg" in "" | *[!0-9]*) echo "$usage" >&2; exit 2 ;; esac ;;
  *) echo "$usage" >&2; exit 2 ;;
esac
[ ${#hosts[@]} -gt 0 ] || { echo "$usage" >&2; exit 2; }
[ $sudo = 0 ] || [ "$action" = stats ] || { echo "$usage" >&2; exit 2; }

# One program from three files: gate, config, then main, without their imports of each other.
program_file=scripts/bimetri/_agent_graph_mcp.py
if [ "$action" = stats ]; then
  # Rollout reader (shared with the backend), Claude report, Codex report.
  program_file=scripts/bimetri/_agent_run_stats_codex.py
  program=$(cat backend/worker/flow/_bimetri_codex_rollout.py
    grep -v '# bundle: drop$' scripts/bimetri/_agent_run_stats.py
    grep -v '# bundle: drop$' "$program_file")
else
  program=$(cat scripts/bimetri/_agent_graph_gate.py
    grep -v '# bundle: drop$' scripts/bimetri/_agent_graph_config.py
    grep -v '# bundle: drop$' "$program_file")
fi
# install reads its own source, the frozen lock and the flow server from stdin (see
# _agent_graph_mcp.py); the flow server is likewise one file from six.
bundle() {
  printf '%s\n' "$program"
  echo "### lock: graphify"
  cat scripts/bimetri/agent-graph-locks/graphify.txt
  echo "### file: graph_flow.py"
  cat scripts/bimetri/_graph_read.py
  grep -v '# bundle: drop$' scripts/bimetri/_graph_reply.py
  cat scripts/bimetri/_graph_budget.py
  cat scripts/bimetri/_graph_calls.py
  grep -v '# bundle: drop$' scripts/bimetri/_graph_flow.py
  grep -v '# bundle: drop$' scripts/bimetri/_graph_pack.py
  grep -v '# bundle: drop$' scripts/bimetri/_graph_flow_server.py
}
as_worker="runuser -u $worker_user -- python3 -c $(printf %q "$program")"
hook_file=scripts/bimetri/_codex_read_hook.py
hook_program=$(cat "$hook_file")
codex_hook="python3 -c $(printf %q "$hook_program") $arg $worker_user"
mcp_list="cd $(printf %q "$repo") && claude mcp list"
mcp_list="runuser -l $worker_user -c $(printf %q "$mcp_list")"
target=(-i "$key")
if [ $direct = 1 ]; then
  as_worker="python3 -c $(printf %q "$program")"
  mcp_list="bash -lc $(printf %q "cd $(printf %q "$repo") && claude mcp list")"
  codex_hook="echo $(printf %q "codex hook: skipped (/etc/codex needs root; run without --direct)")"
  target=()
fi
if [ $sudo = 1 ]; then
  as_worker="sudo -u $worker_user python3 -c $(printf %q "$program")"
  target=(-t)  # sudo asks for the password on the terminal
fi
case "$action" in
  install) commands=("$as_worker install" "$as_worker update all $(printf %q "$repo")") ;;
  update) commands=("$as_worker update all $(printf %q "$repo")") ;;
  mode) commands=("$as_worker mode $arg" "$codex_hook"
                  "$mcp_list 2>&1 | grep -E '^(bimetri-graph|claude\.ai)' || true") ;;
  stats) commands=("$as_worker stats $arg") ;;
esac

for host in "${hosts[@]}"; do
  echo "== $host"
  destination=$host
  if [ $direct = 0 ] && [ $sudo = 0 ]; then destination=root@$host; fi
  for i in "${!commands[@]}"; do
    if [ $dry_run = 1 ]; then
      # The program texts are long; show their file names instead.
      shown=${commands[$i]//"$(printf %q "$program")"/<$program_file>}
      echo "ssh ${target[*]:+${target[*]} }$destination ${shown//"$(printf %q "$hook_program")"/<$hook_file>}"
    elif [ "$action" = install ] && [ "$i" = 0 ]; then
      bundle | ssh "${target[@]}" "$destination" "${commands[$i]}"
    elif [ $sudo = 1 ]; then
      ssh "${target[@]}" "$destination" "${commands[$i]}"
    else
      ssh "${target[@]}" "$destination" "${commands[$i]}" < /dev/null
    fi
  done
done
