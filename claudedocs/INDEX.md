# Project Documentation Index

Quick reference for all project documentation. Claude reads this first to find relevant context.

## Plans

| Doc | Status | Date | Summary |
|-----|--------|------|---------|
| [PR-triggered AI code review](plans/2026-06-05-pr-review-trigger.md) | implemented | 2026-06-05 | `ai-review` label / CI endpoint launches a PR review run that comments on the PR |
| [PR-review polling (webhook-less)](plans/2026-06-05-pr-review-poller.md) | implemented | 2026-06-05 | Outbound poller for `ai-review` PRs (no webhook domain); SHA-based re-review + label flip |
| [Remove the roles abstraction](plans/2026-06-05-remove-roles.md) | implemented | 2026-06-05 | Workflow steps name the agent directly; delete RoleResolver/RoleAssignment/RoleConfig |
| [Simplify project creation](plans/2026-06-08-simplify-project-creation.md) | implemented | 2026-06-08 | Minimal create form: git URL + slug only; all other fields hidden behind "Advanced" toggle |
| [Docs & site agentic update](plans/2026-06-08-docs-agentic-update.md) | implemented | 2026-06-08 | Reframed README, CLAUDE.md, skills, legacy docs (autodev#39) AND the agentickodeweb marketing site (agentickodeweb#3) to the flow-prompt/ADR-009 agentic model; RoleResolver→AgentResolver |
| [Replace workflow templates with flow prompts](plans/2026-06-08-workflows-to-flow-prompts.md) | implemented | 2026-06-08 | Dropped `WorkflowTemplate` + `PhaseExecution` engine; every run is a single flow-prompt agent call (ADR-009, all 5 phases shipped). |
| [Multiple workspace folders on platform server](plans/2026-06-08-multi-workspace-folders.md) | implemented | 2026-06-08 | Add `workspace_folders` JSONB to WorkspaceServer; multi-root scan/discovery; platform server UI |
| [Terminal + Chat Agent Launch as Selected User](plans/2026-06-08-launch-as-user.md) | implemented | 2026-06-08 | Terminal PTY + chat agent + tmux sessions + LaunchAgentModal all run as `worker_user` via `runuser` (no-op when unset); migration 042 |
| [Host machine as default platform workspace](plans/2026-06-08-host-default-workspace.md) | partial | 2026-06-08 | `gh` check + run-as-user seeding + SSH-to-host switch (all OFF by default via `PLATFORM_*`); host-side sshd setup is operator's step |
| [bimetri: project-memory MCP for agents](plans/2026-11-09-bimetri-memory-mcp.md) | implemented | 2026-11-09 | Run-start memory search split (knowledge vs history), `memory-mcp` service with search/list/propose tools, agent proposals on the Memory page (yama 75) |
| [bimetri: local code graph for agents (D2)](plans/2026-11-10-bimetri-graph-memory.md) | in-progress | 2026-11-10 | Incremental code graph for the workers' shared clones over stdio MCP (Graphify, chosen 10 Nov after Phase 1 measurements and a direct quality test), refreshed at run start and on merge. Phase 2: Dual-Graph-style flow (`graph_continue` + caps + gate) on Graphify, installed on the workers; merge refresh built. Trial run #95 correct but $0.357 (2.8× graphless); graph stays (user decision), workers in `mode graphify`; next: smaller `graph_read` output, softer grep cap |
| [bimetri: OpenAI usage card](plans/2026-11-10-bimetri-openai-usage.md) | implemented | 2026-11-10 | Dashboard widgets in the analytics rows: OpenAI Balance card (hand-entered credits via an "Add credit" popup minus spend) and OpenAI Spend chart (this month per UTC day, from the Costs API, same as the platform), 15-min sync, red card + one Slack message on `insufficient_quota`/`credit_balance_exhausted` |
| [bimetri: Task Distribution card](plans/2026-11-11-bimetri-task-distribution.md) | implemented | 2026-11-11 | Dashboard card: runs per day and per server/agent/model/difficulty/type/outcome; a row filters the Runs list |
| [bimetri: Codex credits](plans/2026-11-11-bimetri-codex-credits.md) | implemented | 2026-11-11 | `codex exec --json` usage (input/cached/output) and ChatGPT plan credits from the codex agent's `CODEX_CREDIT_RATES` env var; dollar equivalent from `CODEX_CREDIT_USD` |
| [bimetri: request effort in Gitea's time tracker](plans/2026-11-21-bimetri-time-tracking.md) | implemented | 2026-11-21 | Agent (run start→end), CI (`dev.yml` run up to the `ci-kapisi` status) and human time (trace windows capped 1 h / 10 min, own records win) written to Gitea's time tracker |
| [bimetri: agent subscription limits](plans/2026-11-22-bimetri-agent-subscription-limits.md) | implemented | 2026-11-22 | Dashboard strip: 5h / weekly usage of every Claude and Codex subscription on the workers, one card per account with e-mail, plan and workers |
| [bimetri: Code graph usage card](plans/2026-11-22-bimetri-graph-usage-card.md) | implemented | 2026-11-22 | Dashboard card beside Subscription limits: runs using the graph, calls, estimated tokens saved (≈ $), saved share, per day and per worker; graph line per agent call on Run detail |
| *Plans are in `docs/plans/` — migrate here as they are updated* | | | |

## Implementations

| Doc | Date | Summary |
|-----|------|---------|
| [Research: Autonomous Platform](../claudedocs/research_autonomous_platform_integrations_20260328.md) | 2026-03-28 | Research notes on autonomous agent scheduling and self-sustaining loops |
| [Notion + issue polling](implementations/2026-05-02-notion-and-issue-polling.md) | 2026-05-02 | Notion task source (webhook + poller + bidirectional manager) and generic issue-polling fallback for all trackers |
| [PR-triggered AI code review](implementations/2026-06-05-pr-review-trigger.md) | 2026-06-05 | Restored `pr-review` template; label-gated PR webhooks + CI endpoint + HMAC; comment-mode finalization guard |
| [PR-review polling (webhook-less)](implementations/2026-06-05-pr-review-poller.md) | 2026-06-05 | Outbound poller + provider `list_pull_requests`/`add_label`/`remove_label`; SHA dedup; `ai-review→ai-reviewed` flip |
| [Remove the roles abstraction](implementations/2026-06-05-remove-roles.md) | 2026-06-05 | `AgentResolver` + per-step `agent` field + project/global default; deleted role models/APIs/UI; migration 039/040 |
| [Simplify project creation](implementations/2026-06-08-simplify-project-creation.md) | 2026-06-08 | Minimal `ProjectForm` (URL + name + polling) with Advanced disclosure for autopopulated fields |
| [gh CLI check + multiple workspace folders](implementations/2026-06-08-gh-check-and-workspace-folders.md) | 2026-06-08 | `check_gh_cli` endpoint + GitAccessPanel badge; `workspace_folders` JSONB multi-root scan + form UI (migration 041) |
| [Platform run-as-user + SSH-to-host scaffolding](implementations/2026-06-09-host-execution-runuser.md) | 2026-06-09 | Terminal/chat run as `worker_user` via `runuser`; `PLATFORM_*` config + seed switch to SSH-to-host (OFF by default); runbook |
| [Flow prompts — Phase 1](implementations/2026-06-09-flow-prompts-phase1.md) | 2026-06-09 | ADR-009 Phase 1 (additive, flag-gated): `flow_prompts` table + `flow_prompt_id` + data-source registry + single-agent-call executor; off by default (migration 043) |
| [Flow prompts — Phase 2 (PR-review)](implementations/2026-06-09-flow-prompts-phase2-pr-review.md) | 2026-06-09 | ADR-009 Phase 2: poller/webhook bind PR-review to the `pr-review` flow prompt (flag-gated); executor sets `review_result` → finalization posts comment + flips label (parity) |
| [Flow prompts — Phase 3 (default)](implementations/2026-06-09-flow-prompts-phase3-default.md) | 2026-06-09 | ADR-009 Phase 3: flag on → runs default to the `implement` flow prompt; template creation deprecated (warning) |
| [Flow prompts — Phase 5 (remove engine)](implementations/2026-06-10-flow-prompts-phase5.md) | 2026-06-10 | ADR-009 Phase 5: removed the `WorkflowTemplate`/`PhaseExecution` engine + flag; migration 044 drops the tables (irreversible); flow prompts unconditional |
| [bimetri: OpenAI usage card](implementations/2026-11-10-bimetri-openai-usage.md) | 2026-11-10 | Costs API sync every 15 min, hand-entered credits (popup), remaining balance, quota alert (red card + one notification); migration 047 |
| [bimetri: Task Distribution card](implementations/2026-11-11-bimetri-task-distribution.md) | 2026-11-11 | Pure run classifier shared by `/api/bimetri/analytics/distribution` and the `/api/runs` `dist_*` filter; `TaskDistributionCard` |
| [bimetri: Codex credits](implementations/2026-11-11-bimetri-codex-credits.md) | 2026-11-11 | JSONL parsing in `CLIAdapter`, credits in the executor, seed upgrade (`--json` + rates env var), `CodexUsageNote` on the run page |
| [bimetri: request effort in Gitea's time tracker](implementations/2026-11-21-bimetri-time-tracking.md) | 2026-11-21 | `_bimetri_time_tracking` (idempotent `add_time`, agent + CI), `_bimetri_human_time` (estimate at merge), hooks in `execute_pipeline`, `/webhooks/gitea-ci`, `_bimetri_pr_merged` |
| [bimetri: agent subscription limits](implementations/2026-11-22-bimetri-agent-subscription-limits.md) | 2026-11-22 | Worker probe over stdin (no tokens leave), Claude OAuth usage + Codex app-server adapters, account ↔ worker mapping, 10-min poll; migration 048 |
| [bimetri: Code graph usage card](implementations/2026-11-22-bimetri-graph-usage-card.md) | 2026-11-22 | Graph MCP server logs calls per run (`BIMETRI_RUN_ID`, ancestor `/proc` for Codex), executor collects into `metadata_.graph`, `/api/bimetri/analytics/graph` |
| [bimetri: similar-record check for memory proposals](implementations/2026-11-23-bimetri-memory-similar.md) | 2026-11-23 | `propose_memory` returns `similar` (semantic ≥ 0.60) unless `force`; `replaces` updates a record in place on approval; Memory page shows similar records; migration 051 |
| [bimetri: Codex turns from the rollout](implementations/2026-12-03-bimetri-codex-rollout-turns.md) | 2026-12-03 | Real Codex turns, per-turn context and subagent turns from `~/.codex/sessions` rollouts into `metadata_`; `agent-graph-mcp.sh stats` reports Codex too |
| [Flow prompts — live validation + fixes](implementations/2026-06-09-flow-prompts-validation.md) | 2026-06-09 | Live PR-review run validated the flow engine; fixed CI-endpoint flow binding + executor server resolution; local non-root agent-user caveat |

## Decisions

| Doc | Date | Summary |
|-----|------|---------|
| [001 — Local LLMs First](decisions/001-local-llm-first.md) | 2026-02 | Local LLMs (Ollama) as the default backend, not cloud APIs |
| [003 — Workspace Types](decisions/003-workspace-types.md) | 2026-02 | Three workspace types: local, SSH remote, container |
| [005 — Multi-Agent Pipeline](decisions/005-multi-agent-pipeline.md) | 2026-02 | Superseded by ADR-007 — see below |
| [006 — Multi-Source Task Intake](decisions/006-multi-source-task-intake.md) | 2026-03 | Webhooks from Plane, GitHub, Gitea, GitLab for task ingestion |
| [007 — Composable Step Workflows](decisions/007-composable-step-workflows.md) | 2026-05 | Generic bash + agent step kinds; legacy phases preserved as kind: legacy_phase; triggers as first-class |
| [008 — Direct Agent Selection](decisions/008-direct-agent-selection.md) | 2026-06 | Remove roles; workflow steps name the agent; project/global default; irreversible table drop |
| [009 — Flow Prompts](decisions/009-flow-prompts.md) | 2026-06 | Replace workflow templates with a single agent call (prompt + fetched data); supersedes ADR-007; drop phase_executions + workflow_templates; deprecate comparison; 5-phase rollout |

## Reference Docs

| Doc | Summary |
|-----|---------|
| [Workflows reference (`docs/workflows.md`)](../docs/workflows.md) | Composable step kinds, triggers, templating, workspace strategies, migration from the legacy pipeline. Authoritative ref for ADR-007. |
| [Worker pipeline (`docs/WORKER_PIPELINE.md`)](../docs/WORKER_PIPELINE.md) | Legacy 8-phase pipeline reference (deprecated; preserved as the `default` template — see `workflows.md`). |

## Runbooks

| Doc | Summary |
|-----|---------|
| [Database Migration](runbooks/database-migration.md) | How to create, test, and deploy Alembic migrations in Docker |
| [Release Checklist](runbooks/release-checklist.md) | Steps for tagging, building, and shipping a release |
| [Platform host execution](runbooks/platform-host-execution.md) | Enable `PLATFORM_USER` (run-as) and `PLATFORM_SSH_HOST` (SSH-to-host) for the platform server |
| [bimetri: pgvector + mem0](runbooks/bimetri-mem0-pgvector.md) | Migrate Postgres to pgvector, add mem0, daily DB backup cron, backend mem0 key (project memory in run prompts), initial memory fill with `mem0-bootstrap.py`, `ozellik_gecmisi` written on PR merge, memory proposals from the PR discussion approved on the Memory page, read-only Records tab and LAN-only mem0 dashboard, `memory-mcp` service with agent search and proposal tools, OpenAI spend card (Admin key) |
