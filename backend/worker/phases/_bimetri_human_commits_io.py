# Copyright (c) 2026 Mechemsi. All rights reserved.
# Licensed under AGPLv3. See LICENSE file.
# Commercial licensing: info@mechemsi.com

"""bimetri yamasi: insan commit'lerini Gitea'dan (prompt) ve git'ten (push oncesi koruma) okur."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from backend.models import TaskRun
from backend.worker.phases._bimetri_human_commits import (
    LOG_FORMAT,
    HumanCommit,
    Touch,
    human_commits_from_api,
    human_commits_from_log,
    parse_diff,
    reverted_lines,
)
from backend.worker.phases._bimetri_human_commits_text import (
    HUMAN_COMMITS_UNREADABLE,
    human_commits_section,
)

_DIFF_ARGS = ["-U0", "--no-color", "--no-renames", "--no-ext-diff"]


async def _pr_commits(run: TaskRun, session: AsyncSession, n: int) -> tuple[list, str]:
    """PR commit'leri (dosyalariyla) ve botun login'i."""
    from backend.services.git import get_git_provider
    from backend.services.http_client import get_http_client
    from backend.worker.phases._bimetri_oto import bot_login
    from backend.worker.phases._helpers import get_project_token

    gp = get_git_provider(
        "gitea", get_http_client(), access_token=await get_project_token(run, session)
    )
    r = await gp._client.get(
        f"{gp._base_url}/api/v1/repos/{run.repo_owner}/{run.repo_name}/pulls/{n}/commits",
        headers=gp._headers(),
        params={"files": "true", "verification": "false", "limit": 50},
        timeout=30.0,
    )
    r.raise_for_status()
    return r.json(), await bot_login(gp)


async def human_commits_eki(run: TaskRun, session: AsyncSession) -> str:
    """Inceleme/duzeltme prompt'una 'PR dalindaki insan commit'leri' bolumu."""
    pr = (run.task_source_meta or {}).get("pr_number")
    if not pr or run.git_provider != "gitea":
        return ""
    try:
        commits = human_commits_from_api(*await _pr_commits(run, session, int(pr)))
    except Exception:
        return HUMAN_COMMITS_UNREADABLE
    return human_commits_section(commits, pr)


async def reverted_human_commits(
    git, cwd: str, base: str, pr_branch: str
) -> list[tuple[HumanCommit, dict[str, list[Touch]]]]:
    """Duzeltme commit(ler)inin (origin/<pr_branch>..HEAD) geri aldigi insan commit'leri."""
    log = (
        await git.run_git(
            [
                "-c",
                "core.quotepath=off",
                "log",
                "--no-merges",
                f"--format={LOG_FORMAT}",
                f"origin/{base}..origin/{pr_branch}",
            ],
            cwd=cwd,
        )
    ).stdout
    humans = human_commits_from_log(log)
    if not humans:
        return []
    fix = parse_diff(
        (
            await git.run_git(
                ["-c", "core.quotepath=off", "diff", *_DIFF_ARGS, f"origin/{pr_branch}..HEAD"],
                cwd=cwd,
            )
        ).stdout
    )
    hits = []
    for c in humans:
        shown = (
            await git.run_git(
                ["-c", "core.quotepath=off", "show", "--format=", *_DIFF_ARGS, c.sha], cwd=cwd
            )
        ).stdout
        if touched := reverted_lines(parse_diff(shown), fix):
            hits.append((c, touched))
    return hits
