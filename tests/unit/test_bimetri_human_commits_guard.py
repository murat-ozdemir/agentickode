# Copyright (c) 2026 Mechemsi. All rights reserved.
# Licensed under AGPLv3. See LICENSE file.
# Commercial licensing: info@mechemsi.com

"""bimetri yamasi: duzeltmenin insan commit'lerini geri alma denetimi ve koruma yorumu."""

from backend.worker.phases import _bimetri_human_commits_io as hio
from backend.worker.phases._bimetri_human_commits import HumanCommit, parse_diff, reverted_lines
from backend.worker.phases._bimetri_human_commits_text import guard_comment
from tests.unit.bimetri_sahte import SahteGit
from tests.unit.test_bimetri_human_commits import FIX_OTHER, FIX_REVERTS, HUMAN_SHOW, LOG


class TestRevertGuard:
    def test_parse_diff_collects_lines_per_file(self):
        files = parse_diff(HUMAN_SHOW)
        assert files["pom.xml"].added == {
            "<module>portlet-a</module>": 11,
            "<module>portlet-b</module>": 12,
        }
        assert files["AGENTS.md"].added == {"# Agents": 1}  # '}' yok sayilir

    def test_parse_diff_marks_binary(self):
        files = parse_diff(
            "diff --git a/logo.png b/logo.png\nBinary files a/logo.png and b/logo.png differ\n"
        )
        assert files["logo.png"].binary

    def test_removing_human_lines_is_a_revert(self):
        assert reverted_lines(parse_diff(HUMAN_SHOW), parse_diff(FIX_REVERTS)) == {
            "pom.xml": [
                (11, "-", "<module>portlet-a</module>"),
                (12, "-", "<module>portlet-b</module>"),
            ]
        }

    def test_unrelated_edits_in_same_files_are_not_a_revert(self):
        assert reverted_lines(parse_diff(HUMAN_SHOW), parse_diff(FIX_OTHER)) == {}

    def test_re_adding_lines_human_removed_is_a_revert(self):
        human = parse_diff(
            "diff --git a/a.py b/a.py\n--- a/a.py\n+++ b/a.py\n@@ -1 +0,0 @@\n-debug = True\n"
        )
        fix = parse_diff(
            "diff --git a/a.py b/a.py\n--- a/a.py\n+++ b/a.py\n@@ -0,0 +1 @@\n+debug = True\n"
        )
        assert reverted_lines(human, fix) == {"a.py": [(1, "+", "debug = True")]}

    async def test_guard_reports_human_commit_and_files(self):
        git = SahteGit(
            extra={"log --no-merges": LOG, "show --format=": HUMAN_SHOW, "diff -U0": FIX_REVERTS}
        )
        hits = await hio.reverted_human_commits(git, "/w", "main", "feature/x")
        assert [(c.sha, list(p)) for c, p in hits] == [("aaaaaaaaaaaa1", ["pom.xml"])]
        assert any("origin/main..origin/feature/x" in a for a in git.komutlar[0])
        shown = [a for a in git.komutlar if "show" in a]
        assert [a[-1] for a in shown] == ["aaaaaaaaaaaa1"]  # ajan commit'i incelenmez

    async def test_guard_ignores_agent_only_branch(self):
        log = "bbbbbbbbbbbb2\x1fagentickode@localhost\x1fAgenticKode\x1ffix\n"
        git = SahteGit(extra={"log --no-merges": log, "diff -U0": FIX_REVERTS})
        assert await hio.reverted_human_commits(git, "/w", "main", "feature/x") == []
        assert len(git.komutlar) == 1


class TestGuardComment:
    _HIT = (
        HumanCommit("aaaaaaaaaaaa1", "Gelistirici", "chore: portlet"),
        {"pom.xml": [(11, "-", "<module>portlet-a</module>")], "logo.png": [(None, "ikili", "")]},
    )

    def test_lists_sha_files_and_lines(self):
        text = guard_comment([self._HIT], "feature/x", "agentickode/held-fix/pr-10-run-7", "b" * 40)
        assert "**`aaaaaaaaaaaa1`** Gelistirici: chore: portlet" in text
        assert "pom.xml\n- 11: <module>portlet-a</module>" in text
        assert "logo.png\n  (ikili dosya" in text

    def test_continue_path_applies_held_branch(self):
        text = guard_comment([self._HIT], "feature/x", "agentickode/held-fix/pr-10-run-7", "b" * 40)
        assert "`agentickode/held-fix/pr-10-run-7` dalında bekliyor" in text
        assert f"git cherry-pick {'b' * 40}..origin/agentickode/held-fix/pr-10-run-7" in text
        assert "git push origin feature/x" in text
        assert "**Reddetmek için:**" in text
        assert "ai-test" in text  # uygulandiktan sonra zincir

    def test_unsaved_fix_says_so(self):
        text = guard_comment([self._HIT], "feature/x", None)
        assert "yan dala da kaydedilemedi" in text
        assert "cherry-pick" not in text
