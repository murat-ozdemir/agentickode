# Implementation Log

Persistent record of what was built, when, and by whom.

---

## 2026-12-03 — bimetri: real Codex turns and per-turn context from the rollout

**Tests**: Codex rollout/turns, run stats (Claude and Codex), Codex parsing and graph calls unit
tests passing (54); all unit tests 1611 passing, 137 errors only from `fastmcp` missing locally;
ruff clean on the edited files

- `backend/worker/flow/_bimetri_codex_rollout.py`, `_bimetri_codex_turns.py` (new) — the
  executor reads the call's rollout on the worker over SSH: `turns` = model requests (was tool
  items + 1), `turn_input_max`/`_avg`, `subagents`, `subagent_turns`, `subagent_input_tokens`
- `backend/services/adapters/_bimetri_codex.py` — `codex_thread` from `thread.started`
- `scripts/bimetri/_agent_run_stats_codex.py` (new), `_agent_run_stats.py`, `agent-graph-mcp.sh`
  — `stats` reports Codex rollouts too; "context per turn" for both agents
- Doc: `claudedocs/implementations/2026-12-03-bimetri-codex-rollout-turns.md`

---

## 2026-12-03 — bimetri: gate follows `cd` and awk; stats lists every call per turn

**Tests**: graph gate, run stats and Codex read hook unit tests passing (79). Full suites not run

- `scripts/bimetri/_agent_graph_gate.py` — a `cd DIR` earlier in the shell line moves where
  later relative paths are looked up (run 345 read `Tcw242CommandMapper.java` whole with
  `cd .../tcw242 && sed -n '1,206p' ...`); `awk 1`, `awk '{print}'` and NR ranges over 80 lines
  count as whole reads, a line-picking pattern stays a filter; `NR==` is no longer dropped as a
  `VAR=value` word
- `scripts/bimetri/_agent_run_stats.py` — every tool call in order with its turn, the characters
  its result put into the context, `!` for an error or refusal, and what it asked for (Read path
  with offset/limit, command, arguments); per tool context sums; responses with several tool calls

---

## 2026-11-23 — bimetri: context pack, previous attempt, turn cap (fork, graf tasarruf planı Faz 2)

**Tests**: graph pack/flow/budget/gate/mcp/config/calls, agent step, flow prompts, PR context,
previous run, run tokens and Codex unit tests passing (198); ruff, pyright clean on the edited
files. Full suites not run

- `scripts/bimetri/_graph_pack.py` (new), `_graph_flow_server.py`, `_agent_graph_mcp.py`,
  `agent-graph-mcp.sh` — `agent_graph.py pack graphify ROOT` prints graph_continue's answer and
  the code of up to 5 entries plus callers (≤ 15k chars); writes `pack/<run>.json` and
  `gate/run-<run>`
- `scripts/bimetri/_graph_budget.py`, `_graph_calls.py`, `_agent_graph_gate.py` — the pack counts
  as call 0 for dedupe and as graph_continue for the grep budget and the Claude gate
- `backend/worker/flow/_bimetri_graph_pack.py` (new), `executor.py` — the pack is appended to the
  prompt before the agent call ("" on any failure)
- `backend/worker/flow/_bimetri_previous_run.py` (new), `executor.py` — implement runs get the
  last agent call of the same task_id (files, error, end of its last message, ≤ 1.5k);
  invocation metadata keeps `last_message`
- `backend/worker/steps/agent_step.py`, `cli_adapter.py` — Claude `--max-turns` (implement 80,
  pr_review 40, `MAX_TURNS_<TYPE>` override); the cap's result becomes a readable note
- `scripts/bimetri/_agent_graph_config.py`, `_graph_flow_server.py` — policy ~2.5k → ~1.4k
  characters with the pack and quiet build rules; shorter tool descriptions
- `backend/worker/flow/data_sources.py` — issue body sent only when it differs from the
  description; prompt data JSON keeps Turkish letters (`ensure_ascii=False`)
- `backend/api/_bimetri_pr_context.py` — PR discussion keeps only the newest bot report of each kind

## 2026-11-23 — bimetri: graph reading budget, outline and dedupe (fork, graf tasarruf planı Faz 1)

**Tests**: graph read/budget/flow/gate/shell/config/mcp unit tests, run tokens + Codex unit and
graph usage integration tests, CodeGraphCard/Dashboard frontend tests passing; ruff, pyright,
eslint, tsc clean on the edited files. Full suites not run

- `scripts/bimetri/_graph_reply.py` (new) — graph_read reply: a file over 6,000 characters comes
  as an outline (types and methods with line ranges, Python by indentation); every reply is cut at
  6,000 characters with the next range to read
- `scripts/bimetri/_graph_budget.py` (new) — per agent call `Ledger`: graph_read + graph_callers
  send at most 60,000 characters (`budget_exhausted` past it, answers up to 1,500 still pass),
  every reply ends with what is left; lines already sent (same file, unchanged) get a note naming
  the call that sent them once, then are served
- `scripts/bimetri/_graph_flow.py` — recommendations capped at 8 (was 15), each `why` ends with
  `[read: ~N chars]` (or `outline ~N`)
- `scripts/bimetri/_graph_flow_server.py`, `agent-graph-mcp.sh` — server uses the reply and the
  ledger; bundle joins six files
- `scripts/bimetri/_agent_graph_gate.py` — Claude hook denies a whole read of a large source file
  (Read without a limit ≤ 80, cat/bat/nl/less/more, sed -n or head/tail over 80 lines) once per
  file and session, pointing at graph_read; the retry passes
- `scripts/bimetri/_agent_graph_config.py` — worker policy: outline, read cost, budget, dedupe
- `backend/services/adapters/_bimetri_codex.py`, `executor.py`, `bimetri_run_tokens.py`,
  `graph_usage_repo.py`, `bimetri_graph_usage.py` — Codex `shell_reads` (commands that print a
  source file) in invocation metadata and `run_tokens`
- `frontend/src/components/graph/CodeGraphCard.tsx` — Saved share note shows Codex shell reads

## 2026-11-23 — bimetri: call tokens against the pre-graph baseline (fork)

**Tests**: graph/Codex unit + integration (32) and CodeGraphCard/Dashboard frontend (11) passing;
ruff, pyright, eslint, tsc clean on the edited files. Full suites not run

- `backend/services/adapters/cli_adapter.py`, `_bimetri_codex.py`, `backend/worker/flow/executor.py`
  — invocation metadata keeps Claude's cache_creation/cache_read tokens and `num_turns`, and
  Codex's turns (tool items + final answer)
- `backend/services/bimetri_run_tokens.py` (+ `graph_usage_repo.list_token_rows`) — each graph
  call against the median of calls before the first graph call: same task, agent family and phase,
  else same repo (≥ 3 samples); signed `saved_pct`, turns per call
- `backend/api/bimetri_graph_usage.py` — `run_tokens` in `GET /api/bimetri/analytics/graph`
- `frontend/src/components/graph/CodeGraphCard.tsx` — "Call tokens vs before" tile

## 2026-11-22 — bimetri: Code graph usage and savings card (fork)

**Tests**: new graph tests (unit + integration) and 333 frontend passing; ruff, pyright, eslint, tsc clean. Full backend suite not run here (no Docker; network-bound tests stall)

- `scripts/bimetri/_graph_calls.py`, `_graph_flow_server.py`, `agent-graph-mcp.sh` — graph MCP
  server logs each tool call to `calls/<run>.jsonl`; run id from `BIMETRI_RUN_ID` or an
  ancestor's `/proc/PID/environ` (Codex)
- `backend/worker/flow/_bimetri_graph_calls.py`, `executor.py` — exports the run id, collects the
  log after each agent call into `agent_invocations.metadata_.graph` (failed calls too)
- `backend/api/bimetri_graph_usage.py` (+ service, repository) — `GET /api/bimetri/analytics/graph`
- `frontend/src/components/graph/*` — Code graph card beside Subscription limits (stacked from 3
  accounts); `InvocationGraphNote.tsx` on Run detail
- `tests/integration/test_bimetri_agent_quotas_api.py` — reset time now relative (the fixed
  2026-11-22T10:00 had passed)

## 2026-11-22 — bimetri: paging on Memory → Proposals (fork)

**Tests**: 14 memory frontend tests passing; eslint, tsc clean

- `frontend/src/pages/MemoryProposals.tsx` — pending / approved / rejected are paged in the
  browser with "Per page" (10 / 25 / 50 / 100, default 10, remembered); the API still returns
  every proposal of a status, so the project filter keeps listing all projects

## 2026-11-22 — bimetri: Claude usage credits and model limits on the subscription cards (fork)

**Tests**: 1686 backend (unit + integration), 323 frontend passing; ruff, pyright, eslint, tsc clean

- `backend/services/bimetri_agent_quota/claude_extras.py`, `worker_probe.py`, `claude_adapter.py`
  — usage credits (`spend` / `extra_usage`) and model-scoped limits (`limits`, `seven_day_opus`,
  `seven_day_sonnet`); scoped windows do not count toward `limit_reached`
- `alembic/versions/049_bimetri_agent_quota_credits.py` — `credits` JSON column; API carries
  `credits` and window `scope`
- `frontend/src/components/shared/CreditsLine.tsx`, `AgentQuotaCard.tsx` — "Credits" line, amber
  "On credits" state when past the limit but paying from credits
- `frontend/src/hooks/usePageSize.ts`, `components/memory/MemoryRecords.tsx` — Memory → Records
  gets the Dashboard's "Per page" choice (10 / 25 / 50 / 100, default 10, remembered per browser)

## 2026-11-22 — bimetri: agent subscription limits on the Dashboard (fork)

**Tests**: 1677 backend (unit + integration), 317 frontend passing; ruff, pyright, eslint, tsc clean
**Plan**: `claudedocs/plans/2026-11-22-bimetri-agent-subscription-limits.md`

- `backend/services/bimetri_agent_quota/` — stdlib worker probe sent over stdin (no token leaves
  the worker), Claude OAuth usage and Codex `app-server` adapters, `ADAPTERS` registry,
  `collect` (account ↔ worker mapping) and `summary`
- `alembic/versions/048_bimetri_agent_quotas.py`, `backend/models/bimetri_agent_quota.py` — one
  row per `(provider, account_key)`
- `backend/worker/bimetri_agent_quota_scheduler.py`, `backend/api/bimetri_agent_quotas.py` —
  `AGENT_QUOTA_POLL_SECONDS` (600) loop; `GET /api/bimetri/agent-quotas`, `POST /sync`
- `frontend/src/components/shared/AgentQuotaStrip.tsx`, `AgentQuotaCard.tsx`, `QuotaBar.tsx` —
  "Subscription limits" strip under the stats row: card per account, 5h / Weekly bars with pace
  tick and reset countdown, workers, errors

## 2026-11-11 — bimetri: pending count on the Memory menu (fork)

**Tests**: 299 frontend passing; eslint, tsc clean

- `frontend/src/hooks/useMemoryPendingCount.ts` — polls pending memory proposals every 30 s;
  `notifyMemoryProposalsChanged()` recounts at once after an approve/reject
- `frontend/src/components/memory/PendingBadge.tsx` — amber count on the Memory nav link (99+)

## 2026-11-11 — bimetri: Codex cost in dollars (fork)

**Tests**: 1458 backend (unit + integration), 295 frontend passing; ruff, eslint, tsc clean

- `backend/services/adapters/_bimetri_codex.py` — `cost_usd = codex_credits × CODEX_CREDIT_USD`
  (default 0.04) so Codex lands in `estimated_cost_usd` and the "Cost by Agent" chart
- `backend/seed/_bimetri_codex.py` — seeds `CODEX_CREDIT_USD` on the codex agent when missing
- `frontend/src/components/runs/RunCostSummary.tsx` — "incl. N ChatGPT credits" under the total

## 2026-11-11 — bimetri: Task Distribution card (fork)

**Tests**: 1456 backend (unit + integration), 295 frontend passing; ruff, eslint, tsc clean
**Plan**: `claudedocs/plans/2026-11-11-bimetri-task-distribution.md`

- `backend/services/bimetri_run_distribution.py`, `repositories/run_distribution_repo.py`,
  `api/bimetri_distribution.py` — per-day and per-value run counts for 7d / 30d / all
- `backend/api/runs.py`, `repositories/task_run_repo.py` — `dist_dim` / `dist_value` / `dist_range`
  filter on the Runs list, same classifier as the card
- `frontend/src/components/distribution/` — card with "Color by" stacked bars, six lists, top-5
  models; `pages/Dashboard.tsx` filter chip
- dev-1 data: model written into the 20 early backfilled invocations (runs 5–24)

## 2026-11-11 — bimetri: Codex token usage and ChatGPT plan credits (fork)

**Tests**: 1289 backend unit, 287 frontend passing; ruff, eslint, tsc clean
**Plan**: `claudedocs/plans/2026-11-11-bimetri-codex-credits.md`

- `backend/services/adapters/_bimetri_codex.py` — `codex exec --json` JSONL: last agent message,
  summed `turn.completed` usage (input / cached input / output), credits from per-model rates
- `backend/seed/_bimetri_codex.py` — `--json` after `codex exec` in codex templates,
  `CODEX_CREDIT_RATES` env var on the codex agent (edits kept)
- `backend/worker/flow/executor.py` — credits and token breakdown into the invocation `metadata_`;
  no dollar cost for Codex
- `frontend/src/components/runs/CodexUsageNote.tsx`, `utils/codexUsage.ts` — credits beside the
  dollar cost in the activity panel, call drawer and cost summary

## 2026-11-10 — bimetri: runs table paging and multi-word search (fork)

**Tests**: 1277 backend unit, 281 frontend passing; ruff, eslint, tsc clean

- `frontend/src/components/shared/Pagination.tsx`, `utils/pageItems.ts` — first/last, numbered
  pages (`1 … 4 5 6 … 12`) and "Go to" page; also on Memory › Records
- `backend/repositories/task_run_repo.py` — search splits into words; each must match the title,
  description, project or run number (`96`/`#96`); `%`/`_` are literal
- `frontend/src/pages/Dashboard.tsx` — a live update that empties the current page moves to the
  last page

## 2026-11-10 — bimetri: OpenAI API spend card (fork)

**Tests**: 1273 backend unit, 276 frontend passing; ruff, pyright, eslint, tsc clean
**Plan**: `claudedocs/plans/2026-11-10-bimetri-openai-usage.md`

- `backend/services/bimetri_openai_usage.py` + scheduler — Costs API daily spend (Admin key), UTC
  days stored in `bimetri_openai_costs` (migration 047), summary with remaining balance
- `backend/services/bimetri_openai_alert.py` — `insufficient_quota`/`credit_balance_exhausted` from
  mem0 or the proposal call → red card + one notification; cleared by a credit entry
- `backend/api/bimetri_openai.py` — summary, sync, credit CRUD
- `frontend/src/components/shared/OpenAIBalanceCard.tsx`, `OpenAISpendChart.tsx`,
  `OpenAICreditsModal.tsx` — balance card and daily spend chart in the analytics rows, "Add credit"
  popup (English UI); spend is an area chart (31 days fit), popup lists the latest 5 with
  "Show all", page width raised to 1600px

## 2026-11-10 — bimetri: graph gate budget, merge-time graph refresh, D2 trial (fork)

**Tests**: 1397 backend passing; ruff and pyright clean
**Plan**: `claudedocs/plans/2026-11-10-bimetri-graph-memory.md` (`in-progress`)

- `scripts/bimetri/_agent_graph_gate.py` — Claude hook: deny tools until `graph_continue`, then
  enforce its `max_supplementary_greps` on Grep/Glob/`fallback_rg`/shell searches
- `backend/services/bimetri_graph.py` — merge webhook refreshes clone + graph on idle workers
  under a per-clone flock; `workspace_setup` waits on that lock
- Trial run #95: correct (5/5, CI green) but $0.357 vs $0.129 graphless; a measurement, not a
  decision: the graph stays (user decision), workers in `mode graphify` with the gate
- `scripts/bimetri/_graph_read.py` (new), `_graph_flow.py` — from #95: use sites as `path:LINE`
  with their statement, `graph_read path:LINE` window, `graph_callers` by `Class::method`;
  gate denies only the first search past the budget (`3d2be2f`, 1258 unit tests)

## 2026-06-05 — Remove the roles abstraction (v0.5.2+)

**Commits**: `323480a` (backend), `c9d108a` (frontend + drop migration)
**Tests**: 1325 backend passing; 282 frontend passing
**Files**: ~80 changed (~3200 lines net removed)

Replaced the role → RoleAssignment → agent indirection with direct agent selection. A
workflow step names an `agent`; otherwise the per-project default (`ProjectConfig.default_agent`)
or global default (`AgentSettings.is_default`, seeded claude) runs.

- `backend/services/agent_resolver.py` — new `AgentResolver.resolve_agent` (builds adapter from AgentSettings)
- All worker phases/steps migrated off `role_resolver`; `get_phase_role`→`get_phase_agent`;
  `phase_uses_agent` keys off `default_agent_mode`; prompts from fallbacks + `AgentSettings.minimal_mode`
- Deleted RoleResolver, RoleAssignment/RoleConfig/RolePromptOverride models, role APIs/repos/schemas/seed,
  frontend Roles page + role API clients; added a per-step Agent picker
- Migrations 039 (add `is_default`/`minimal_mode`/`default_agent`, seed claude) + 040 (drop role tables, irreversible)
- ADR: `claudedocs/decisions/008-direct-agent-selection.md`
- Executed in 5 verified phases; mapping + deletions run via multi-agent fan-out with the suites as the gate

## 2026-06-05 — Webhook-less PR-review polling + label flip (v0.5.2+)

**Commit**: `1c35773`
**Tests**: 15 added, 1397 total passing
**Files**: 15 changed (5 new)

Outbound polling so PR reviews work on a local server with no public webhook domain.
The `IssuePollerScheduler` now also scans open PRs labelled `ai-review`/`ai-reviewed`
and launches a review run; the PR head commit SHA on the run is the dedup key
(review once per SHA, re-review on new commits), and finalization flips the label to
`ai-reviewed` as a visible marker.

- `backend/services/git/{protocol,github,gitea,gitlab,bitbucket}.py` — `list_pull_requests`,
  `add_label`, `remove_label` (Gitea resolves label name→id with pagination; Bitbucket label no-op)
- `backend/services/task_source_polling/pr_review_poller.py` — `poll_pr_reviews` (SHA dedup, in-flight guard, git_connections token resolution)
- `backend/worker/issue_poller_scheduler.py` — `_poll_project` also runs the PR poll for git projects
- `backend/worker/phases/finalization.py` — `_flip_review_label` (best-effort)
- `backend/api/_pr_webhook_helpers.py` — `build_pr_review_run` stores `pr_head_sha`
- Docs: `claudedocs/{plans,implementations}/2026-06-05-pr-review-poller.md`
- Reviewed via adversarial multi-agent pass (2 fixed: token mismatch, Gitea pagination)

---

## 2026-06-05 — PR-triggered AI code review (v0.5.2+)

**Commit**: `5b0a1a2`
**Tests**: 17 added, 1380 total passing
**Files**: 17 changed (9 new)

Reconnected the disconnected PR-review flow. A PR labelled `ai-review`
(GitHub/Gitea `pull_request` events) or a CI call to `POST /api/webhooks/pr-review`
now launches a single-pass review run (`pr_fetch → reviewing → finalization`) that
fetches the PR diff and posts the AI review as a PR comment.

- `backend/services/webhook_security.py` — `verify_hmac_sha256` + `verify_shared_secret` (constant-time)
- `backend/api/_pr_webhook_helpers.py` — `read_verified_body` / `build_pr_review_run` / `handle_pr_event` (HMAC, label-gating via TriggerMatcher, in-flight dedupe, project_id fallback)
- `backend/api/webhooks_pr.py` — `github-pr` / `gitea-pr` routes + CI `pr-review` route (optional `X-CI-Token`)
- `backend/seed/workflow_templates.py` — restored `pr-review` template; un-deprecated; re-sync stale system rows
- `backend/worker/pipeline.py` — PR-review runs use their template even on autonomous projects; fail loudly if unresolvable
- `backend/worker/phases/finalization.py` — comment-mode posts review, skips push + workspace cleanup
- `backend/worker/phases/pr_fetch.py` — parse changed-file list into the reviewer prompt
- Config: `github_webhook_secret`, `gitea_webhook_secret`, `ci_trigger_secret`
- Docs: `claudedocs/plans/` + `claudedocs/implementations/2026-06-05-pr-review-trigger.md`
- Reviewed via adversarial multi-agent pass (14 findings confirmed/fixed, 3 dismissed)

## 2026-03-28 — Autonomous Platform Integrations (v0.3.0+)

**Commit**: `8014f0f`
**Tests**: 69 added, 1147 total passing
**Files**: 57 changed (56 new, 4143 lines added)

### Phase 0: Run Factory Extraction
- Extracted `_create_task_run()` from `backend/api/webhooks.py` into shared `backend/services/run_factory.py`
- All webhook handlers and new sources reuse this factory

### Phase 1: Cron/Heartbeat Agent Scheduler
- `backend/worker/scheduler.py` — `TaskScheduler` polls `scheduled_tasks` table every 30s, dispatches due tasks as `TaskRun` rows
- `backend/services/cron_parser.py` — Validate, compute next occurrence, human-readable cron descriptions (wraps `croniter`)
- `backend/api/scheduled_tasks.py` — CRUD endpoints + manual trigger
- `backend/repositories/scheduled_task_repo.py` — `list_due()` with `FOR UPDATE SKIP LOCKED`
- `backend/mcp/tools/scheduling.py` — 4 MCP tools: list, create, update, trigger
- Dependency added: `croniter>=3.0.0`

### Phase 2: Event-Driven Auto-Dispatch Rules Engine
- `backend/models/automation_rules.py` — `AutomationRule` model with event_source, event_filter (JSONB), action_type, cooldown
- `backend/services/rules_engine.py` — `RulesEngine` matches events against rules, executes `create_run` actions
- `backend/services/rules_dispatcher.py` — `RulesDispatcher` subscribes to broadcaster global events
- `backend/api/automation_rules.py` — CRUD endpoints
- `backend/mcp/tools/automation.py` — 3 MCP tools: list, create, update
- Migration: `031_add_automation_rules.py`

### Phase 3: Monitoring Webhooks (Sentry/Datadog/Grafana/PagerDuty)
- `backend/api/webhooks_monitoring.py` — 4 webhook endpoints with deduplication
- `backend/services/monitoring/payload_parsers.py` — Provider-specific payload parsers into unified `MonitoringEvent`
- `backend/services/monitoring/severity.py` — Severity threshold comparison
- `backend/api/monitoring_rules.py` — CRUD for monitoring rules
- Migration: `032_monitoring_rule_enhancements.py` (dedup columns)

### Phase 4: Bidirectional Task Management
- `backend/services/task_management/protocol.py` — `TaskManager` protocol (update_status, add_comment, create_issue)
- `backend/services/task_management/github_manager.py` — Label-based status sync + issue creation
- `backend/services/task_management/plane_manager.py` — State group transitions via Plane API
- `backend/services/task_management/linear_manager.py` — GraphQL API with agent session tracking
- `backend/services/task_management/status_sync.py` — `StatusSyncer` listens to run events, updates external trackers
- `backend/api/webhooks_linear.py` — Linear issue webhook handler
- `backend/api/webhooks_pr_comment.py` — `@agentickode` PR comment → auto-response run
- Config: `linear_api_key`, `linear_webhook_secret`, `plane_api_url`, `plane_api_key`

### Phase 5: Bidirectional Messaging + Remote Agent Relay
- `backend/services/messaging/command_parser.py` — Parse "run myproject fix bug" → structured `Command`
- `backend/services/messaging/command_executor.py` — Execute commands using platform services
- `backend/services/messaging/agent_relay.py` — Bridge Slack/Discord ↔ running agents via tmux send-keys + capture-pane
- `backend/api/webhooks_slack.py` — Slack Events API + slash commands with signature verification
- `backend/api/webhooks_discord.py` — Discord Interactions endpoint
- Config: `slack_signing_secret`, `slack_bot_token`, `discord_public_key`, `discord_bot_token`

### Phase 6: Org-Level Memory + Obsidian Integration
- `backend/services/memory/org_memory.py` — `OrgMemoryService` stores/queries cross-project knowledge in ChromaDB `org_memory` collection
- `backend/services/memory/learning_extractor.py` — Extracts learnings from review results, test failures, planning decisions
- `backend/services/memory/obsidian_sync.py` — Read/write Obsidian vaults via Local REST API plugin
- `backend/api/memory.py` — Store, query, sync endpoints
- `backend/mcp/tools/memory.py` — 3 MCP tools: query_org_memory, store_knowledge, sync_obsidian_vault
- `backend/worker/phases/_memory_hook.py` — Post-pipeline hook for automatic learning extraction

### Background Services Added to Lifespan
- `TaskScheduler` — polls scheduled tasks
- `RulesDispatcher` — evaluates automation rules on events
- `StatusSyncer` — syncs run status to external task trackers
