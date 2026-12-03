# Copyright (c) 2026 Mechemsi. All rights reserved.
# Licensed under AGPLv3. See LICENSE file.
# Commercial licensing: info@mechemsi.com

"""bimetri yamasi: PR yorumuyla duzeltme kosusunun finalization adimi."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from backend.worker.phases import finalization
from tests.unit.bimetri_sahte import SahteGit, SahteGitea

_META = {
    "pr_head_branch": "feature/x",
    "review_mode": "fix",
    "pr_number": 5,
    "pr_url": "https://gitea.test/org/repo/pulls/5",
}


class TestDuzeltmeKosusu:
    @pytest.fixture(autouse=True)
    async def _project_parent(self, db_session):
        from backend.models import ProjectConfig

        db_session.add(
            ProjectConfig(project_id="proj-1", project_slug="x", repo_owner="o", repo_name="r")
        )
        await db_session.commit()

    async def _calistir(
        self,
        db_session,
        make_task_run,
        mock_services,
        git: SahteGit,
        gp=None,
        dosyalar=("A.java",),
        push=None,
    ):
        run = make_task_run(
            pr_url=None,
            task_source_meta=dict(_META),
            coding_results={
                "agent": "agent/codex@agent-2",
                "model": "gpt-6-luna",
                "response": "Kod issue ile uyumlu.",
            },
        )
        db_session.add(run)
        await db_session.commit()
        gp = gp or AsyncMock()
        # PR dosyalari ve CI dispatch istekleri sahte Gitea'dan
        gp.sahte = SahteGitea()
        gp.sahte.dosya[5] = list(dosyalar)
        gp.sahte.pr[5] = {"head": {"sha": "abc123", "ref": "f"}}
        gp._client, gp._base_url, gp._headers = (
            gp.sahte._client,
            gp.sahte._base_url,
            gp.sahte._headers,
        )
        push = push or AsyncMock()
        with (
            patch(
                "backend.worker.phases.finalization.get_ssh_for_run",
                new=AsyncMock(return_value=AsyncMock()),
            ),
            patch("backend.worker.phases.finalization.RemoteSandbox") as mock_sb_cls,
            patch(
                "backend.worker.phases.finalization.broadcaster",
                new=MagicMock(log=AsyncMock(), event=AsyncMock()),
            ),
            patch("backend.worker.phases.finalization._push_to_pr_branch", new=push),
            patch("backend.worker.phases.finalization.RemoteGitOps", return_value=git),
            patch("backend.worker.phases.finalization.get_project_token", new=AsyncMock()),
            patch("backend.worker.phases.finalization.get_git_provider", return_value=gp),
        ):
            mock_sb_cls.return_value.stop_sandbox = AsyncMock()
            await finalization.run(run, db_session, mock_services)
        return gp, push

    async def test_pushes_and_restarts_test_chain(self, db_session, make_task_run, mock_services):
        gp, push = await self._calistir(db_session, make_task_run, mock_services, SahteGit())
        push.assert_awaited_once()
        gp.add_label.assert_awaited_once_with("org/repo", 5, "ai-test")
        govde = gp.post_pr_comment.await_args.args[2]
        assert govde.startswith("## Düzeltme push edildi (1 commit)")
        alt = govde.replace("​", "").rsplit("\n", 1)[-1]
        assert alt.startswith("Ajan: agent/codex@agent-2 · Model: gpt-6-luna · Koşu: [#")

    async def test_docs_only_fix_skips_test_and_starts_ci(
        self, db_session, make_task_run, mock_services
    ):
        gp, _ = await self._calistir(
            db_session, make_task_run, mock_services, SahteGit(), dosyalar=("README.md",)
        )
        gp.add_label.assert_not_awaited()
        assert gp.sahte.dispatch[0][1] == {"ref": "f", "inputs": {"sha": "abc123"}}

    async def test_no_new_commit_posts_reason_then_fails(
        self, db_session, make_task_run, mock_services
    ):
        gp = AsyncMock()
        with (
            patch("backend.worker.phases.finalization.get_git_provider", return_value=gp),
            pytest.raises(RuntimeError, match="degisiklik birakmadi"),
        ):
            await self._calistir(
                db_session, make_task_run, mock_services, SahteGit(ahead="0"), gp=gp
            )
        govde = gp.post_pr_comment.await_args.args[2]
        assert govde.startswith("## Düzeltme: değişiklik yapılmadı\n\nKod issue ile uyumlu.")
        assert "`status/on-hold`" in govde
        assert "Koşu: [#" in govde

    async def test_touching_tests_stops_chain(self, db_session, make_task_run, mock_services):
        git = SahteGit(diff="src/main/A.java\nmod/src/test/ATest.java")
        with pytest.raises(RuntimeError, match="test dosyalarina dokundu"):
            await self._calistir(db_session, make_task_run, mock_services, git)

    async def _insan_geri_alma(self, db_session, make_task_run, mock_services, push_hatasi=None):
        from tests.unit.test_bimetri_human_commits import FIX_REVERTS, HUMAN_SHOW, LOG

        git = SahteGit(
            extra={
                "log --no-merges": LOG,
                "show --format=": HUMAN_SHOW,
                "diff -U0": FIX_REVERTS,
                "rev-parse": "c" * 40,
            }
        )
        gp = AsyncMock()
        push = AsyncMock(side_effect=push_hatasi)
        with pytest.raises(RuntimeError, match="insan commit'lerini geri aliyordu") as hata:
            await self._calistir(db_session, make_task_run, mock_services, git, gp=gp, push=push)
        return git, gp, push, str(hata.value)

    async def test_reverting_human_commit_holds_fix_on_side_branch(
        self, db_session, make_task_run, mock_services
    ):
        git, gp, push, hata = await self._insan_geri_alma(db_session, make_task_run, mock_services)
        held = push.await_args.args[1]
        assert held.startswith("HEAD:refs/heads/agentickode/held-fix/pr-5-run-")
        push.assert_awaited_once()  # PR dalina push yok, yalniz yan dal
        gp.remove_label.assert_not_awaited()  # zincir ilerlemedi
        govde = gp.post_pr_comment.await_args.args[2]
        assert govde.startswith("## Düzeltme push edilmedi: insan commit'lerine dokunuyordu")
        assert "**`aaaaaaaaaaaa1`** Gelistirici: chore: portlet modulleri" in govde
        assert "pom.xml\n- 11: <module>portlet-a</module>" in govde
        dal = held.removeprefix("HEAD:refs/heads/")
        assert f"git cherry-pick {'c' * 40}..origin/{dal}" in govde
        assert "git push origin feature/x" in govde
        assert "ai-test` koy" not in govde  # test korumasinin talimati burada gecersiz
        assert "dalinda bekliyor" in hata
        log_args = next(a for a in git.komutlar if "log" in a)
        assert log_args[-1] == "origin/main..origin/feature/x"

    async def test_side_branch_push_failure_still_stops_and_says_so(
        self, db_session, make_task_run, mock_services
    ):
        _, gp, _, hata = await self._insan_geri_alma(
            db_session, make_task_run, mock_services, push_hatasi=RuntimeError("x")
        )
        govde = gp.post_pr_comment.await_args.args[2]
        assert "yan dala da kaydedilemedi" in govde
        assert "bekliyor" not in hata

    async def test_agent_commits_do_not_trigger_human_guard(
        self, db_session, make_task_run, mock_services
    ):
        git = SahteGit(
            extra={
                "log --no-merges": "b2\x1fagentickode@localhost\x1fAgenticKode\x1ffix\n",
                "diff -U0": "x",
            }
        )
        _, push = await self._calistir(db_session, make_task_run, mock_services, git)
        push.assert_awaited_once()
