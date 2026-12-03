# Copyright (c) 2026 Mechemsi. All rights reserved.
# Licensed under AGPLv3. See LICENSE file.
# Commercial licensing: info@mechemsi.com

"""bimetri yamasi: PR dalindaki insan commit'leri (algilama, prompt bolumu, geri alma denetimi)."""

from unittest.mock import AsyncMock, patch

from backend.worker.phases import _bimetri_human_commits_io as hio
from backend.worker.phases._bimetri_human_commits import (
    HumanCommit,
    human_commits_from_api,
    human_commits_from_log,
    is_agent_commit,
)
from backend.worker.phases._bimetri_human_commits_text import human_commits_section

HUMAN_SHOW = """diff --git a/pom.xml b/pom.xml
index 1111111..2222222 100644
--- a/pom.xml
+++ b/pom.xml
@@ -10,0 +11,2 @@
+    <module>portlet-a</module>
+    <module>portlet-b</module>
diff --git a/AGENTS.md b/AGENTS.md
new file mode 100644
--- /dev/null
+++ b/AGENTS.md
@@ -0,0 +1,2 @@
+# Agents
+}
"""

FIX_REVERTS = """diff --git a/pom.xml b/pom.xml
--- a/pom.xml
+++ b/pom.xml
@@ -11,2 +10,0 @@
-    <module>portlet-a</module>
-    <module>portlet-b</module>
diff --git a/src/A.java b/src/A.java
--- a/src/A.java
+++ b/src/A.java
@@ -3 +3 @@
-int a = 1;
+int a = 2;
"""

FIX_OTHER = """diff --git a/pom.xml b/pom.xml
--- a/pom.xml
+++ b/pom.xml
@@ -20,0 +21 @@
+    <module>other</module>
diff --git a/AGENTS.md b/AGENTS.md
--- a/AGENTS.md
+++ b/AGENTS.md
@@ -2 +2 @@
-}
+};
"""

LOG = (
    "aaaaaaaaaaaa1\x1fdev@example.com\x1fGelistirici\x1fchore: portlet modulleri\n"
    "bbbbbbbbbbbb2\x1fagentickode@localhost\x1fAgenticKode\x1ffix: PR #10 yorumundaki istek\n"
)

API_COMMITS = [
    {
        "sha": "aaaaaaaaaaaa1",
        "parents": [{"sha": "p"}],
        "author": {"login": "gelistirici"},
        "commit": {
            "message": "chore: portlet modulleri\n\nayrinti",
            "author": {
                "name": "Gelistirici",
                "email": "dev@example.com",
                "date": "2026-12-01T10:00:00Z",
            },
        },
        "files": [{"filename": "pom.xml"}, {"filename": "AGENTS.md"}],
    },
    {
        "sha": "bbbbbbbbbbbb2",
        "parents": [{"sha": "aaaaaaaaaaaa1"}],
        "author": None,
        "commit": {
            "message": "fix",
            "author": {"name": "agentickode", "email": "AgenticKode@localhost"},
        },
        "files": [{"filename": "pom.xml"}],
    },
    {
        "sha": "cccccccccccc3",
        "parents": [{"sha": "x"}, {"sha": "y"}],
        "author": {"login": "gelistirici"},
        "commit": {"message": "Merge branch 'main'", "author": {"email": "dev@example.com"}},
    },
    {
        "sha": "dddddddddddd4",
        "parents": [{"sha": "z"}],
        "author": {"login": "agentickode-bot"},
        "commit": {"message": "test", "author": {"email": "bot@example.com"}},
    },
]


class TestDetection:
    def test_agent_identity_is_the_commit_email_or_bot_login(self):
        assert is_agent_commit("agentickode@localhost")
        assert is_agent_commit(" AgenticKode@LOCALHOST ")
        assert is_agent_commit("x@example.com", "bot", "bot")
        assert not is_agent_commit("dev@example.com", "gelistirici", "bot")
        assert not is_agent_commit("dev@example.com", "", "")

    def test_api_skips_agent_and_merge_commits(self):
        commits = human_commits_from_api(API_COMMITS, bot="agentickode-bot")
        assert [c.sha for c in commits] == ["aaaaaaaaaaaa1"]
        c = commits[0]
        assert (c.author, c.subject, c.date) == (
            "Gelistirici",
            "chore: portlet modulleri",
            "2026-12-01T10:00",
        )
        assert c.files == ["pom.xml", "AGENTS.md"]

    def test_log_skips_agent_commits(self):
        commits = human_commits_from_log(LOG)
        assert [(c.sha, c.author) for c in commits] == [("aaaaaaaaaaaa1", "Gelistirici")]


class TestPromptSection:
    def test_section_lists_commits_with_files(self):
        c = HumanCommit(
            "aaaaaaaaaaaa1", "Gelistirici", "chore: portlet", "2026-12-01T10:00", ["pom.xml"]
        )
        ek = human_commits_section([c], 10)
        assert "## PR dalındaki insan commit'leri (PR #10" in ek
        assert "- `aaaaaaaaaa` Gelistirici, 2026-12-01T10:00: chore: portlet" in ek
        assert "Dosyalar: `pom.xml`" in ek
        assert "@" not in ek

    def test_no_human_commits_no_section(self):
        assert human_commits_section([], 10) == ""

    async def test_eki_reads_pr_commits(self, make_task_run):
        run = make_task_run(git_provider="gitea", task_source_meta={"pr_number": 10})
        oku = AsyncMock(return_value=(API_COMMITS, "agentickode-bot"))
        with patch.object(hio, "_pr_commits", new=oku):
            ek = await hio.human_commits_eki(run, None)
        assert oku.await_args.args[2] == 10
        assert "aaaaaaaaaa" in ek and "bbbbbbbbbb" not in ek

    async def test_eki_fetch_failure_warns_not_to_assume(self, make_task_run):
        run = make_task_run(git_provider="gitea", task_source_meta={"pr_number": 10})
        with patch.object(hio, "_pr_commits", new=AsyncMock(side_effect=RuntimeError("x"))):
            ek = await hio.human_commits_eki(run, None)
        assert "insan commit'i olmadığını varsayma" in ek

    async def test_eki_without_pr_is_empty(self, make_task_run):
        run = make_task_run(git_provider="gitea", task_source_meta={})
        assert await hio.human_commits_eki(run, None) == ""
